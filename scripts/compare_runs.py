"""Paired comparison of two retrieval runs, with the minimum detectable difference.

Unpaired confidence intervals on two configurations overlap heavily here even when one is
consistently better, because most of the variance is between queries, not between systems.
Pairing removes that shared variance: the resampling unit is the query, and the statistic is
the per-query difference.

The power calculation is inline rather than a module because it is asked once, of one
evaluation set, to set one threshold.

    uv run python scripts/compare_runs.py --baseline dense --candidate hybrid --metric recall@5
"""

import argparse
import json
from pathlib import Path

import numpy as np

RUNS = Path("data/eval/runs")
RNG = np.random.default_rng(20260816)
N_BOOTSTRAP = 10_000


def load_scores(config: str, metric: str) -> dict[int, float]:
    data = json.loads((RUNS / f"{config}.json").read_text(encoding="utf-8"))
    return {p["issue_number"]: float(p[metric]) for p in data["per_item"]}


def paired_bootstrap(diff: np.ndarray) -> dict:
    n = len(diff)
    draws = np.array([diff[RNG.integers(0, n, n)].mean() for _ in range(N_BOOTSTRAP)])
    lo, hi = np.percentile(draws, [2.5, 97.5])
    # Two-sided p by sign flipping: how often does a random relabelling of which system won
    # produce a mean difference at least as large as the observed one?
    signs = RNG.choice([-1.0, 1.0], size=(N_BOOTSTRAP, n))
    null = (signs * diff).mean(axis=1)
    p_value = float((np.abs(null) >= abs(diff.mean())).mean())
    return {
        "mean_difference": float(diff.mean()),
        "ci95": [float(lo), float(hi)],
        "p_permutation": p_value,
        "n_pairs": n,
        "n_better": int((diff > 0).sum()),
        "n_worse": int((diff < 0).sum()),
        "n_tied": int((diff == 0).sum()),
    }


def minimum_detectable_difference(diff: np.ndarray, power: float = 0.8) -> float:
    """Smallest true difference this evaluation set could detect at 95% confidence.

    Uses the observed per-query difference spread as the standard deviation estimate, which
    is the honest input: it already contains however much the two systems agree.
    """
    n = len(diff)
    sd = float(diff.std(ddof=1))
    z_alpha, z_power = 1.96, 0.84  # two-sided 5%, 80% power
    return (z_alpha + z_power) * sd / np.sqrt(n)


def required_n(diff: np.ndarray) -> int | None:
    """How many queries it would take to establish the effect actually observed."""
    effect = abs(float(diff.mean()))
    if effect == 0:
        return None
    sd = float(diff.std(ddof=1))
    return int(np.ceil(((1.96 + 0.84) * sd / effect) ** 2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--metric", default="recall@5")
    args = parser.parse_args()

    base, cand = load_scores(args.baseline, args.metric), load_scores(args.candidate, args.metric)
    shared = sorted(set(base) & set(cand))
    if len(shared) != len(base) or len(shared) != len(cand):
        print(
            f"warning: comparing on {len(shared)} shared queries "
            f"({len(base)} baseline, {len(cand)} candidate)"
        )

    diff = np.array([cand[i] - base[i] for i in shared])
    result = paired_bootstrap(diff)
    mdd = minimum_detectable_difference(diff)

    result |= {
        "baseline": args.baseline,
        "candidate": args.candidate,
        "metric": args.metric,
        "baseline_mean": float(np.mean([base[i] for i in shared])),
        "candidate_mean": float(np.mean([cand[i] for i in shared])),
        "minimum_detectable_difference": float(mdd),
        "n_required_for_observed_effect": required_n(diff),
    }

    print(
        f"{args.metric}: {args.baseline} {result['baseline_mean']:.3f} -> "
        f"{args.candidate} {result['candidate_mean']:.3f}"
    )
    print(
        f"  paired difference {result['mean_difference']:+.3f} "
        f"[{result['ci95'][0]:+.3f}, {result['ci95'][1]:+.3f}]"
    )
    print(f"  permutation p = {result['p_permutation']:.4f}")
    print(
        f"  queries better/worse/tied: {result['n_better']}/{result['n_worse']}/{result['n_tied']}"
    )
    print(f"  minimum detectable difference at n={result['n_pairs']}, 80% power: {mdd:.3f}")
    need = result["n_required_for_observed_effect"]
    if need:
        verdict = "established" if abs(diff.mean()) >= mdd else "NOT established at this n"
        print(f"  effect is {verdict}; confirming it would need n≈{need} queries")

    out = RUNS / f"compare_{args.baseline}_vs_{args.candidate}_{args.metric.replace('@', '')}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
