"""Measure a retrieval configuration against the maintainer-cited evaluation set.

Metric definitions, stated because "Recall@k" is used for two different things in IR:

  Recall@k  fraction of queries with at least one relevant chunk in the top k. The agent
            needs one good passage to answer, and page-level ground truth can contain a
            dozen chunks, so proportion-of-all-relevant-retrieved would be capped below 1
            by page size rather than by retrieval quality.
  MRR       mean reciprocal rank of the first relevant chunk. Pairs with the above: it asks
            how near the top that one good passage landed.

Per-item scores are written out because the regression test in slice 5 is paired over them.

    uv run python scripts/eval_retrieval.py --config dense
"""

import argparse
import asyncio
import json
from pathlib import Path

import numpy as np
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from support_agent.retrieval import dense_search, hybrid_search, lexical_search, matches_target
from support_agent.settings import get_settings

EVAL = Path("data/eval/retrieval.jsonl")
OUT_DIR = Path("data/eval/runs")
K_VALUES = (1, 3, 5, 10)
MAX_K = max(K_VALUES)
RNG = np.random.default_rng(20260816)
N_BOOTSTRAP = 2000

CONFIGS = {
    "dense": dense_search,
    "lexical": lexical_search,
    "hybrid": hybrid_search,
}


def bootstrap_ci(values: list[float]) -> tuple[float, float, float]:
    arr = np.asarray(values, dtype=float)
    draws = [arr[RNG.integers(0, len(arr), len(arr))].mean() for _ in range(N_BOOTSTRAP)]
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return float(arr.mean()), float(lo), float(hi)


async def run(config: str) -> dict:
    search = CONFIGS[config]
    items = [json.loads(line) for line in EVAL.open(encoding="utf-8") if line.strip()]

    engine = create_async_engine(get_settings().database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    per_item = []
    async with sessionmaker() as session:
        for item in items:
            hits = await search(session, item["query"], k=MAX_K)
            targets = item["relevant_targets"]
            ranks = [
                i + 1 for i, h in enumerate(hits) if any(matches_target(h, t) for t in targets)
            ]
            first = ranks[0] if ranks else None
            per_item.append(
                {
                    "issue_number": item["issue_number"],
                    "url": item["url"],
                    "granularity": item["granularity"],
                    "first_relevant_rank": first,
                    "reciprocal_rank": 1.0 / first if first else 0.0,
                    **{f"recall@{k}": float(bool(first and first <= k)) for k in K_VALUES},
                    "retrieved": [
                        {"chunk_id": h.chunk_id, "url": h.full_url, "score": round(h.score, 4)}
                        for h in hits[:MAX_K]
                    ],
                }
            )
    await engine.dispose()

    summary = {"config": config, "n": len(per_item)}
    for k in K_VALUES:
        point, lo, hi = bootstrap_ci([p[f"recall@{k}"] for p in per_item])
        summary[f"recall@{k}"] = [round(point, 4), round(lo, 4), round(hi, 4)]
    point, lo, hi = bootstrap_ci([p["reciprocal_rank"] for p in per_item])
    summary["mrr"] = [round(point, 4), round(lo, 4), round(hi, 4)]

    for gran in ("section", "page"):
        subset = [p for p in per_item if p["granularity"] == gran]
        if subset:
            summary[f"recall@5_{gran}"] = round(float(np.mean([p["recall@5"] for p in subset])), 4)
            summary[f"n_{gran}"] = len(subset)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{config}.json").write_text(
        json.dumps({"summary": summary, "per_item": per_item}, indent=2), encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="dense", choices=sorted(CONFIGS))
    args = parser.parse_args()

    summary = asyncio.run(run(args.config))
    print(f"config: {summary['config']}   n={summary['n']}")
    for k in K_VALUES:
        point, lo, hi = summary[f"recall@{k}"]
        print(f"  Recall@{k:<3} {point:.3f}  [{lo:.3f}, {hi:.3f}]")
    point, lo, hi = summary["mrr"]
    print(f"  MRR      {point:.3f}  [{lo:.3f}, {hi:.3f}]")
    print(
        f"  Recall@5 by ground-truth granularity: "
        f"section {summary.get('recall@5_section')} (n={summary.get('n_section')}), "
        f"page {summary.get('recall@5_page')} (n={summary.get('n_page')})"
    )


if __name__ == "__main__":
    main()
