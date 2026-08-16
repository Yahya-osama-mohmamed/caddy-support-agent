"""Categorise retrieval failures by root cause, so the next change is chosen by evidence.

Each category is decided by a rule over the run output rather than by reading, so the counts
can be re-derived and argued with.

    uv run python scripts/analyse_failures.py --config dense
"""

import argparse
import asyncio
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urldefrag

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from support_agent.db import DocChunk
from support_agent.settings import get_settings

RUNS = Path("data/eval/runs")
EVAL = Path("data/eval/retrieval.jsonl")

# Backticked spans and bare snake_case/CAPS tokens are the identifiers users paste in:
# directive names, option keys, error strings.
IDENTIFIER = re.compile(r"`([^`\n]{2,40})`|\b([a-z]+_[a-z_]{2,30})\b|\b([A-Z]{3,}[A-Z_]*)\b")


def identifiers(text: str) -> set[str]:
    found = set()
    for match in IDENTIFIER.finditer(text):
        token = next(g for g in match.groups() if g)
        token = token.strip().lower()
        if 2 < len(token) <= 40:
            found.add(token)
    return found


async def target_text() -> dict[tuple[str, str | None], str]:
    """Documentation text keyed the same way ground truth is, so a target can be looked up.

    Keyed on (url, anchor) rather than chunk id: an id-keyed lookup silently returned empty
    text after the evaluation set moved to stable targets, which zeroed the identifier
    category and made the taxonomy look like a different finding than it is.
    """
    engine = create_async_engine(get_settings().database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as session:
        rows = (
            await session.execute(select(DocChunk.url, DocChunk.anchor, DocChunk.content))
        ).all()
    await engine.dispose()

    text_by_target: dict[tuple[str, str | None], str] = {}
    for url, anchor, content in rows:
        base = url.rstrip("/")
        text_by_target[(base, anchor)] = text_by_target.get((base, anchor), "") + " " + content
        # A page-level target matches any chunk on the page.
        text_by_target[(base, None)] = text_by_target.get((base, None), "") + " " + content
    return text_by_target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="dense")
    args = parser.parse_args()

    run = json.loads((RUNS / f"{args.config}.json").read_text(encoding="utf-8"))
    per_item = run["per_item"]
    ev = {
        json.loads(line)["issue_number"]: json.loads(line)
        for line in EVAL.open(encoding="utf-8")
        if line.strip()
    }
    text_by_target = asyncio.run(target_text())

    misses = [p for p in per_item if p["first_relevant_rank"] is None]
    hits = [p for p in per_item if p["first_relevant_rank"] is not None]
    categories = Counter()
    examples: dict[str, list[int]] = {}

    for p in misses:
        item = ev[p["issue_number"]]
        wanted_pages = {t["url"].rstrip("/") for t in item["relevant_targets"]}
        got_pages = {urldefrag(h["url"])[0].rstrip("/") for h in p["retrieved"]}

        query_ids = identifiers(item["query"])
        relevant_text = " ".join(
            text_by_target.get((t["url"].rstrip("/"), t["anchor"]), "")
            for t in item["relevant_targets"]
        ).lower()
        shared = {t for t in query_ids if t in relevant_text}

        if wanted_pages & got_pages:
            cat = "right_page_wrong_section"
        elif shared:
            cat = "identifier_in_target_but_unranked"
        elif len(item["query"]) >= 700:
            cat = "long_diluted_query"
        else:
            cat = "topic_mismatch_concept_page"

        categories[cat] += 1
        examples.setdefault(cat, []).append(p["issue_number"])

    q_miss = [len(ev[p["issue_number"]]["query"]) for p in misses]
    q_hit = [len(ev[p["issue_number"]]["query"]) for p in hits]

    print(f"config {args.config}: {len(per_item)} queries, {len(misses)} complete misses at k=10\n")
    print("failure taxonomy (each miss assigned to exactly one category, first rule that fires):")
    for cat, n in categories.most_common():
        share = 100 * n / len(misses)
        print(f"  {cat:<36} {n:>3}  ({share:>4.0f}% of misses)  e.g. #{examples[cat][0]}")
    print(f"\nmedian query chars: miss {np.median(q_miss):.0f}, hit {np.median(q_hit):.0f}")

    n_ids = sum(1 for p in misses if identifiers(ev[p["issue_number"]]["query"]))
    print(f"misses whose query contains an identifier token: {n_ids}/{len(misses)}")

    (RUNS / f"{args.config}_failures.json").write_text(
        json.dumps(
            {
                "n_queries": len(per_item),
                "n_misses": len(misses),
                "categories": dict(categories.most_common()),
                "examples": {k: v[:5] for k, v in examples.items()},
                "median_query_chars": {
                    "miss": float(np.median(q_miss)),
                    "hit": float(np.median(q_hit)),
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
