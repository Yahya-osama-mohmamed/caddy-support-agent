"""CI regression gate for retrieval.

CI applies a stable rule and does not run a significance test: it measures Recall@5 on a
fixed subset and fails if the drop against the committed baseline exceeds a threshold that
was derived offline. A gate that ran a hypothesis test per pull request would change its own
false-positive rate with every change to the evaluation set.

    uv run python scripts/ci_gate.py --config hybrid              # check
    uv run python scripts/ci_gate.py --config hybrid --update     # record a new baseline
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

import numpy as np
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from support_agent.retrieval import dense_search, hybrid_search, lexical_search, matches_target
from support_agent.settings import get_settings

EVAL = Path("data/eval/retrieval.jsonl")
BASELINE = Path("ci/retrieval_baseline.json")
SUBSET_SIZE = 124
SEED = 20260816
K = 5
# Retrieve the same depth the reported metric uses, then score the top K. Requesting only K
# would shrink the fusion candidate pool and make the gate measure a different quantity from
# the Recall@5 in RESULTS.md, which it did until this was noticed.
RETRIEVE_K = 10

CONFIGS = {"dense": dense_search, "lexical": lexical_search, "hybrid": hybrid_search}


def subset() -> list[dict]:
    """A fixed, seeded subset so the gate measures code changes and nothing else."""
    items = [json.loads(line) for line in EVAL.open(encoding="utf-8") if line.strip()]
    items.sort(key=lambda i: i["issue_number"])
    rng = np.random.default_rng(SEED)
    index = rng.choice(len(items), size=min(SUBSET_SIZE, len(items)), replace=False)
    return [items[i] for i in sorted(index)]


def derive_threshold(scores: list[float]) -> float:
    """Two standard errors of Recall@5 on this subset, rounded up to a round number.

    The gate should not fire on the noise that resampling the subset would produce. With
    per-query scores in {0, 1}, the standard error is sqrt(p(1-p)/n); two of those is the
    band inside which a measured drop tells you nothing. The derivation lives here rather
    than in a comment so a changed subset size cannot silently invalidate the number.
    """
    p = float(np.mean(scores))
    standard_error = float(np.sqrt(p * (1 - p) / len(scores)))
    return round(2 * standard_error, 2)


async def measure(config: str) -> tuple[float, list[float]]:
    search = CONFIGS[config]
    items = subset()
    engine = create_async_engine(get_settings().database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    scores: list[float] = []
    async with sessionmaker() as session:
        for item in items:
            hits = await search(session, item["query"], k=RETRIEVE_K)
            targets = item["relevant_targets"]
            scores.append(float(any(matches_target(h, t) for h in hits[:K] for t in targets)))
    await engine.dispose()
    return float(np.mean(scores)), scores


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="hybrid", choices=sorted(CONFIGS))
    parser.add_argument(
        "--update", action="store_true", help="Write the measured value as baseline"
    )
    args = parser.parse_args()

    measured, scores = asyncio.run(measure(args.config))
    threshold = derive_threshold(scores)

    if args.update:
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(
            json.dumps(
                {
                    "config": args.config,
                    "metric": f"recall@{K}",
                    "subset_size": len(scores),
                    "seed": SEED,
                    "value": round(measured, 4),
                    "threshold": threshold,
                    "threshold_derivation": (
                        "two standard errors of a proportion at this subset size: 2*sqrt(p(1-p)/n)"
                    ),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"baseline written: recall@{K}={measured:.4f} threshold={threshold}")
        return 0

    if not BASELINE.exists():
        print("no baseline recorded; run with --update first", file=sys.stderr)
        return 2

    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    drop = baseline["value"] - measured
    allowed = baseline["threshold"]

    print(f"config          {args.config}")
    print(f"subset          n={len(scores)} (seed {SEED})")
    print(f"baseline        recall@{K} = {baseline['value']:.4f}")
    print(f"measured        recall@{K} = {measured:.4f}")
    print(f"change          {measured - baseline['value']:+.4f}")
    print(f"allowed drop    {allowed:.4f}")

    if drop > allowed:
        print(f"\nFAIL: recall@{K} dropped {drop:.4f}, more than the allowed {allowed:.4f}")
        return 1
    print("\nPASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
