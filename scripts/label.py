"""Resumable labelling CLI for the answer-quality evaluation set.

Scoring format: a 3-point ordinal rubric, decided before anything else because the agreement
metric, the judge design and the regression test all depend on it.

    2  resolves      the answer would let the user fix their problem unaided
    1  partial       correct direction, but incomplete, or missing a step the user needs
    0  does not      wrong, ungrounded, or answers a different question

Binary was rejected: "partial" is where nearly all the real disagreement lives, and folding
it into either neighbour throws away the signal the judge most needs to learn. A 5- or
7-point scalar was rejected as false precision — two labellers will not separate a 6 from a
7 reliably, and unreliable levels inflate disagreement without adding information.

Agreement metric: quadratic-weighted Cohen's kappa. The scale is ordinal, so a 2-vs-0
disagreement is a worse error than 2-vs-1, and weighted kappa is the metric that says so.
Unweighted kappa treats every disagreement alike, which would be wrong here.

    uv run python scripts/label.py --labeller yahya
    uv run python scripts/label.py --labeller yahya --overlap   # the double-labelled subset
"""

import argparse
import json
import random
from pathlib import Path

import numpy as np

CORPUS = Path("data/corpus/qa_pairs.jsonl")
OUT_DIR = Path("data/labels")
SEED = 20260816

# The subset both labellers score, so human-human agreement — the ceiling any judge can
# reach — can be estimated at all.
OVERLAP_SIZE = 50


def simulate_kappa_interval(n: int, true_kappa: float = 0.6, trials: int = 400) -> float:
    """Half-width of the 95% interval on weighted kappa at this sample size.

    Simulated rather than derived: the closed-form standard error for weighted kappa assumes
    marginals this evaluation set will not have, and simulating from the rating distribution
    we actually expect is both easier to check and easier to defend.
    """
    rng = np.random.default_rng(SEED)
    # Expected marginal over the three levels, from the corpus being mostly answerable.
    marginal = np.array([0.2, 0.3, 0.5])
    estimates = []
    for _ in range(trials):
        a = rng.choice(3, size=n, p=marginal)
        # Second rater agrees with probability tied to the target kappa, else rates at random.
        agree = rng.random(n) < true_kappa
        b = np.where(agree, a, rng.choice(3, size=n, p=marginal))
        estimates.append(weighted_kappa(a, b))
    lo, hi = np.percentile(estimates, [2.5, 97.5])
    return float(hi - lo) / 2


def weighted_kappa(a: np.ndarray, b: np.ndarray, k: int = 3) -> float:
    """Quadratic-weighted Cohen's kappa over a k-level ordinal scale."""
    observed = np.zeros((k, k))
    for x, y in zip(a, b, strict=True):
        observed[int(x), int(y)] += 1
    observed /= observed.sum()
    row, col = observed.sum(axis=1), observed.sum(axis=0)
    expected = np.outer(row, col)
    weights = np.array([[((i - j) / (k - 1)) ** 2 for j in range(k)] for i in range(k)])
    denominator = (weights * expected).sum()
    if denominator == 0:
        return 1.0
    return float(1 - (weights * observed).sum() / denominator)


def print_sizing() -> None:
    print("Label-set sizing — half-width of the 95% interval on weighted kappa (kappa~0.6):")
    for n in (30, 50, 75, 100, 150, 200):
        print(f"  n={n:<4} +/- {simulate_kappa_interval(n):.3f}")
    print(
        "  Reading: weighted kappa is expensive to pin down. At n=50 the interval spans about\n"
        "  0.47, which cannot separate a usable judge from an unusable one. n=150 buys +/-0.15\n"
        "  and n=200 only improves it to +/-0.13, so 150 is where the cost per unit of\n"
        "  certainty stops being worth paying. The overlap subset is sized at 50 because it is\n"
        "  for a sanity read on the human ceiling, not a precise estimate of it.\n"
    )


def load_items() -> list[dict]:
    items = [json.loads(line) for line in CORPUS.open(encoding="utf-8") if line.strip()]
    rng = random.Random(SEED)
    rng.shuffle(items)
    return items


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--labeller", required=True)
    parser.add_argument("--overlap", action="store_true", help="Label the shared subset only")
    parser.add_argument("--sizing", action="store_true", help="Print sizing table and exit")
    args = parser.parse_args()

    if args.sizing:
        print_sizing()
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{args.labeller}{'_overlap' if args.overlap else ''}.jsonl"

    done: set[int] = set()
    if out_path.exists():
        with out_path.open(encoding="utf-8") as f:
            done = {json.loads(line)["issue_number"] for line in f if line.strip()}

    items = load_items()
    if args.overlap:
        items = items[:OVERLAP_SIZE]

    remaining = [i for i in items if i["issue_number"] not in done]
    print_sizing()
    print(f"{len(done)} already labelled, {len(remaining)} remaining -> {out_path}\n")

    with out_path.open("a", encoding="utf-8") as f:
        for index, item in enumerate(remaining, start=1):
            print("=" * 78)
            print(f"[{index}/{len(remaining)}]  #{item['issue_number']}  {item['title']}")
            print("-" * 78)
            print("QUESTION:", " ".join(item["question"].split())[:900])
            print("-" * 78)
            print("REFERENCE ANSWER:", " ".join(item["reference_answer"].split())[:900])
            print("-" * 78)
            print("  2 = resolves   1 = partial   0 = does not   s = skip   q = save and quit")

            while True:
                choice = input("score> ").strip().lower()
                if choice in {"0", "1", "2", "s", "q"}:
                    break
                print("  enter 0, 1, 2, s or q")

            if choice == "q":
                print("saved.")
                return
            if choice == "s":
                continue

            reason = input("why?> ").strip()
            f.write(
                json.dumps(
                    {
                        "issue_number": item["issue_number"],
                        "url": item["url"],
                        "labeller": args.labeller,
                        "score": int(choice),
                        "reason": reason,
                    }
                )
                + "\n"
            )
            f.flush()

    print("\nall items labelled.")


if __name__ == "__main__":
    main()
