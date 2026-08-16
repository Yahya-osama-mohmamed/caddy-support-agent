"""Filter the raw issue dump into evaluation question/answer pairs, and report the funnel.

Every filter here is a claim about why an issue cannot serve as evaluation ground truth.
The funnel counts are written to data/corpus/filter_report.json so the drop reasons in
RESULTS.md are the ones the code actually applied.

    uv run python scripts/build_corpus.py
"""

import json
import random
import re
from collections import Counter
from pathlib import Path

RAW = Path("data/raw/caddy_issues.jsonl")
OUT_DIR = Path("data/corpus")

MAINTAINER = {"OWNER", "MEMBER", "COLLABORATOR"}

# Caddy 2.0 GA. The knowledge base is the current v2 documentation, so v1-era answers
# describe syntax that no longer exists and cannot be grounded in the corpus we retrieve over.
V2_CUTOFF = "2020-05-04"

MIN_ANSWER_CHARS = 300
MIN_QUESTION_CHARS = 80

QUOTE_LINE = re.compile(r"^\s*>.*$", re.MULTILINE)
# Trailing sentence punctuation is not part of the URL. Without the trim, links written mid
# sentence ("see /docs/caddyfile.") resolve to nothing and are silently lost as ground truth.
DOCS_URL = re.compile(r"https?://caddyserver\.com/docs[^\s)\]]*[^\s)\].,;:!?'\"]")

# Caddy maintainers append a standing form letter redirecting usage questions to the
# community forum. It is not part of the answer, and it inflated 27% of replies past the
# length bar, so it is stripped before the answer is measured or stored.
BOILERPLATE = re.compile(
    r"(for next time|next time),?\s*please ask your usage questions.*?(?=\n\n|\Z)"
    r"|please ask your usage questions on the \[?caddy community.*?(?=\n\n|\Z)"
    r"|we prefer to keep the github issue (board|tracker) for bugs.*?(?=\n\n|\Z)"
    r"|thanks for (trying|using) caddy!",
    re.IGNORECASE | re.DOTALL,
)
# A reply whose whole content is "fixed in #123" / "duplicate of #456" carries no explanation.
POINTER_ONLY = re.compile(
    r"^\W*(fixed|closed|resolved|duplicate|dupe|see|merged)\b[^.]{0,60}(#\d+|https?://\S+)\W*$",
    re.IGNORECASE | re.DOTALL,
)


def answer_text(body: str) -> str:
    """A reply reduced to its own explanatory content: no quoted question, no form letter."""
    return BOILERPLATE.sub("", QUOTE_LINE.sub("", body or "")).strip()


def load_raw() -> list[dict]:
    with RAW.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def build() -> None:
    rows = load_raw()
    dropped = Counter()
    kept = []

    for row in rows:
        issue, comments = row["issue"], row["comments"]
        op = issue["user"]["login"]

        if issue["created_at"] < V2_CUTOFF:
            dropped["pre_caddy_v2"] += 1
            continue

        question = (issue.get("body") or "").strip()
        if len(question) < MIN_QUESTION_CHARS:
            dropped["question_too_short"] += 1
            continue

        replies = [
            c
            for c in comments
            if c["user"]["login"] != op and c.get("author_association") in MAINTAINER
        ]
        if not replies:
            dropped["no_maintainer_reply"] += 1
            continue

        scored = sorted(replies, key=lambda c: len(answer_text(c["body"] or "")), reverse=True)
        best = scored[0]
        best_text = answer_text(best["body"] or "")

        if POINTER_ONLY.match(best_text):
            dropped["pointer_only_answer"] += 1
            continue
        if len(best_text) < MIN_ANSWER_CHARS:
            dropped["answer_too_short"] += 1
            continue

        kept.append(
            {
                "issue_number": issue["number"],
                "url": issue["html_url"],
                "created_at": issue["created_at"],
                "state_reason": issue.get("state_reason"),
                "title": issue["title"],
                "question": question,
                "reference_answer": best_text,
                "reference_answer_author": best["user"]["login"],
                "reference_answer_url": best["html_url"],
                "all_maintainer_replies": [answer_text(c["body"] or "") for c in scored],
                # Retained for slice 2: real maintainer-authored links into the documentation.
                "cited_docs_urls": sorted(
                    {u for c in replies for u in DOCS_URL.findall(c["body"] or "")}
                ),
            }
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUT_DIR / "qa_pairs.jsonl").open("w", encoding="utf-8") as f:
        for item in kept:
            f.write(json.dumps(item) + "\n")

    with_docs = sum(1 for k in kept if k["cited_docs_urls"])
    report = {
        "source_repo": "caddyserver/caddy",
        "source_filter": "state:closed label:'question :grey_question:'",
        "raw_issues": len(rows),
        "kept": len(kept),
        "dropped": dict(dropped.most_common()),
        "thresholds": {
            "v2_cutoff": V2_CUTOFF,
            "min_answer_chars_excluding_quotes_and_boilerplate": MIN_ANSWER_CHARS,
            "min_question_chars": MIN_QUESTION_CHARS,
            "maintainer_associations": sorted(MAINTAINER),
        },
        "kept_with_cited_docs_urls": with_docs,
    }
    (OUT_DIR / "filter_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Fixed seed so the sample you hand-check is the sample this run produced.
    rng = random.Random(20260816)
    sample = rng.sample(kept, min(30, len(kept)))
    with (OUT_DIR / "handcheck_sample.jsonl").open("w", encoding="utf-8") as f:
        for item in sample:
            f.write(json.dumps(item) + "\n")
    write_handcheck_markdown(sample)

    total_dropped = sum(dropped.values())
    print(f"raw issues:        {len(rows)}")
    for reason, n in dropped.most_common():
        print(f"  dropped {reason:<24} {n:>4}")
    print(f"  dropped {'TOTAL':<24} {total_dropped:>4}")
    print(f"kept:              {len(kept)}  ({100 * len(kept) / len(rows):.0f}% of raw)")
    print(f"kept citing docs:  {with_docs}")


def write_handcheck_markdown(sample: list[dict]) -> None:
    """Render the sample for reading by eye; JSONL is unreadable for manual review."""
    lines = [
        "# Corpus hand-check sample",
        "",
        f"{len(sample)} pairs drawn at random (seed 20260816) from `qa_pairs.jsonl`.",
        "For each: is this a real question, and does the reference answer actually answer it?",
        "",
    ]
    for n, item in enumerate(sample, 1):
        lines += [
            f"## {n}. [#{item['issue_number']}]({item['url']}) — {item['title']}",
            "",
            f"*{item['created_at'][:10]} · answered by {item['reference_answer_author']} "
            f"· closed as {item['state_reason']}*",
            "",
            "**Question**",
            "",
            "> " + item["question"].replace("\n", "\n> "),
            "",
            "**Reference answer**",
            "",
            "> " + item["reference_answer"].replace("\n", "\n> "),
            "",
        ]
        if item["cited_docs_urls"]:
            lines += ["Cited docs: " + ", ".join(f"<{u}>" for u in item["cited_docs_urls"]), ""]
        lines += ["---", ""]
    (OUT_DIR / "handcheck_sample.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    build()
