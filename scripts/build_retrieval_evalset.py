"""Build the retrieval evaluation set from maintainer-cited documentation links.

Ground truth is the set of documentation URLs a Caddy maintainer actually linked when
answering the question. No relevance label here was produced by a model.

A cited URL only becomes ground truth if it resolves to something in the index. Links to
pages that no longer exist, or to anchors that have since been renamed, are dropped and
counted — silently keeping them would make the ceiling on recall lower than 1.0 for reasons
that have nothing to do with retrieval quality.

Targets are (url, anchor) pairs, not chunk row IDs. Row IDs change every time the index is
rebuilt, which silently zeroed the whole evaluation the first time a chunking change was
tested — the metric collapsed to 0.000 and looked like a catastrophic regression when it was
really the eval set pointing at rows that no longer existed. An anchor of null means any
chunk from that page counts.

    uv run python scripts/build_retrieval_evalset.py
"""

import asyncio
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urldefrag, urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from support_agent.db import DocChunk
from support_agent.settings import get_settings

CORPUS = Path("data/corpus/qa_pairs.jsonl")
OUT = Path("data/eval/retrieval.jsonl")
REPORT = Path("data/eval/retrieval_build_report.json")

# Issue bodies carry logs, configs and templates. The retrieval query should look like the
# question a user asks, so the body is truncated to its opening prose.
MAX_QUERY_CHARS = 700
CODE_FENCE = re.compile(r"```.*?```", re.DOTALL)


def normalise(url: str) -> tuple[str, str | None]:
    base, frag = urldefrag(url)
    base = base.rstrip("/")
    parsed = urlparse(base)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}", (frag or None)


def build_query(item: dict) -> str:
    body = CODE_FENCE.sub(" ", item["question"])
    body = re.sub(r"\s+", " ", body).strip()
    return f"{item['title']}. {body[:MAX_QUERY_CHARS]}".strip()


async def main() -> None:
    engine = create_async_engine(get_settings().database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as session:
        rows = (await session.execute(select(DocChunk))).scalars().all()
        by_url: dict[str, list[DocChunk]] = {}
        by_url_anchor: dict[tuple[str, str], list[DocChunk]] = {}
        for chunk in rows:
            by_url.setdefault(chunk.url.rstrip("/"), []).append(chunk)
            if chunk.anchor:
                by_url_anchor.setdefault((chunk.url.rstrip("/"), chunk.anchor), []).append(chunk)
    await engine.dispose()

    items = [json.loads(line) for line in CORPUS.open(encoding="utf-8") if line.strip()]
    stats = Counter()
    out = []

    for item in items:
        if not item["cited_docs_urls"]:
            continue
        stats["pairs_with_citations"] += 1

        targets: set[tuple[str, str | None]] = set()
        matched_anchor = False
        for raw in item["cited_docs_urls"]:
            base, anchor = normalise(raw)
            if base not in by_url:
                stats["citation_page_not_in_index"] += 1
                continue
            if anchor and (base, anchor) in by_url_anchor:
                targets.add((base, anchor))
                matched_anchor = True
                stats["citation_resolved_to_section"] += 1
            elif anchor:
                # Anchor renamed or pointing at a sub-heading we merged; fall back to the
                # page, which is a weaker but still honest target.
                targets.add((base, None))
                stats["citation_anchor_missing_used_page"] += 1
            else:
                targets.add((base, None))
                stats["citation_resolved_to_page"] += 1

        if not targets:
            stats["dropped_no_resolvable_citation"] += 1
            continue

        out.append(
            {
                "issue_number": item["issue_number"],
                "url": item["url"],
                "query": build_query(item),
                "relevant_targets": [
                    {"url": u, "anchor": a}
                    for u, a in sorted(targets, key=lambda t: (t[0], t[1] or ""))
                ],
                "cited_docs_urls": item["cited_docs_urls"],
                "granularity": "section" if matched_anchor else "page",
            }
        )
        stats["kept"] += 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for row in out:
            f.write(json.dumps(row) + "\n")

    n_section = sum(1 for r in out if r["granularity"] == "section")
    report = {
        "n_eval_items": len(out),
        "granularity": {"section": n_section, "page": len(out) - n_section},
        "median_relevant_targets": sorted(len(r["relevant_targets"]) for r in out)[len(out) // 2],
        "counts": dict(stats.most_common()),
    }
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    for key, value in stats.most_common():
        print(f"  {key:<38} {value:>5}")
    print(
        f"\neval items: {len(out)}  (section-level {n_section}, page-level {len(out) - n_section})"
    )
    print(f"median relevant targets per query: {report['median_relevant_targets']}")


if __name__ == "__main__":
    asyncio.run(main())
