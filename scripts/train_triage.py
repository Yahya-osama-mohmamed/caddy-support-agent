"""Train the cheap triage tier and tune its confidence gate against a stated cost ratio.

Embeddings are cached to disk because the classifier gets refit many times while the gate
is tuned, and re-encoding 2,000 issues each time dominates the runtime.

    uv run python scripts/train_triage.py
"""

import json
import pickle
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score

DATA = Path("data/triage")
CACHE = Path("data/triage/embeddings")
MODEL_DIR = Path("models")
EMBED_MODEL = "BAAI/bge-small-en-v1.5"

# Costs are relative to one escalation to a human, which is 1.
#
# Auto-handling a ticket that was not actually a question sends a user a confident answer to
# a question they did not ask; that is the error the whole cascade exists to avoid. Routing a
# ticket to the wrong queue costs a human triage cycle — worse than escalating, far cheaper
# than a wrong answer. Both ratios are business judgements, not measurements, which is why
# they are named here and in DECISIONS.md rather than buried as magic numbers.
COST_WRONG_AUTO_HANDLE = 10.0
COST_WRONG_ROUTE = 3.0
COST_ESCALATE = 1.0

# Selected on the validation split; see RESULTS.md. C=1.0 was materially underfit.
LOGREG_C = 4.0
CLASS_WEIGHT = "balanced"

RNG = np.random.default_rng(20260816)
N_BOOTSTRAP = 2000


def load(split: str) -> list[dict]:
    return [json.loads(line) for line in (DATA / f"{split}.jsonl").open(encoding="utf-8")]


def embed(texts: list[str], split: str) -> np.ndarray:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{split}.npy"
    if path.exists():
        cached = np.load(path)
        if len(cached) == len(texts):
            return cached
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(EMBED_MODEL)
    vecs = model.encode(texts, batch_size=32, show_progress_bar=True, normalize_embeddings=True)
    np.save(path, vecs)
    return vecs


def bootstrap_ci(y_true: np.ndarray, y_pred: np.ndarray, metric) -> tuple[float, float, float]:
    """Percentile bootstrap over test items — the resampling unit is the ticket."""
    point = metric(y_true, y_pred)
    n = len(y_true)
    draws = []
    for _ in range(N_BOOTSTRAP):
        idx = RNG.integers(0, n, n)
        if len(set(y_true[idx])) < 2:
            continue
        draws.append(metric(y_true[idx], y_pred[idx]))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return point, lo, hi


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Interval for a proportion. The gate acts on tens of tickets, where the normal
    approximation is wrong and a bootstrap over the same few points is not much better."""
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def _proportion(mask: np.ndarray) -> dict | None:
    """Point estimate plus Wilson interval for a correct/incorrect mask."""
    n = int(mask.size)
    if n == 0:
        return None
    k = int(mask.sum())
    lo, hi = wilson(k, n)
    return {"value": round(k / n, 4), "ci95": [round(lo, 4), round(hi, 4)], "n": n}


def tune_threshold(
    conf: np.ndarray, correct: np.ndarray, eligible: np.ndarray, cost_wrong: float
) -> dict:
    """Lowest-expected-cost confidence threshold for one automated action.

    `eligible` marks the tickets this action would apply to at all (predicted question for
    auto_handle, predicted anything else for route). Among those, acting above the threshold
    costs `cost_wrong` when the prediction is wrong and nothing when it is right; acting below
    it means escalating instead, which costs COST_ESCALATE whether or not it was necessary.
    """
    best = None
    for tau in np.unique(np.round(conf[eligible], 4)) if eligible.any() else [1.0]:
        acted = eligible & (conf >= tau)
        n_wrong = int((acted & ~correct).sum())
        n_escalated = int((eligible & ~acted).sum())
        cost = cost_wrong * n_wrong + COST_ESCALATE * n_escalated
        if best is None or cost < best["cost"]:
            best = {
                "tau": float(tau),
                "cost": float(cost),
                "n_acted": int(acted.sum()),
                "n_wrong": n_wrong,
                "n_escalated": n_escalated,
                "precision_when_acted": float(correct[acted].mean()) if acted.any() else 0.0,
            }
    return best


def main() -> None:
    train, val, test = load("train"), load("val"), load("test")
    Xtr, Xva, Xte = (
        embed([e["text"] for e in s], n)
        for s, n in ((train, "train"), (val, "val"), (test, "test"))
    )
    ytr = np.array([e["label"] for e in train])
    yva = np.array([e["label"] for e in val])
    yte = np.array([e["label"] for e in test])

    clf = LogisticRegression(max_iter=3000, C=LOGREG_C, class_weight=CLASS_WEIGHT)
    clf.fit(Xtr, ytr)

    # Does the embedding model earn its dependency? If TF-IDF matched it, it would not.
    tfidf = TfidfVectorizer(max_features=50_000, ngram_range=(1, 2), min_df=2)
    Ttr = tfidf.fit_transform([e["text"] for e in train])
    Tte = tfidf.transform([e["text"] for e in test])
    tfidf_clf = LogisticRegression(max_iter=3000, C=LOGREG_C, class_weight=CLASS_WEIGHT).fit(
        Ttr, ytr
    )
    tfidf_pred = tfidf_clf.predict(Tte)

    pred_te = clf.predict(Xte)
    majority = np.full(len(yte), "question")

    results: dict = {
        "embed_model": EMBED_MODEL,
        "n_train": len(train),
        "n_val": len(val),
        "n_test": len(test),
        "cost_wrong_auto_handle": COST_WRONG_AUTO_HANDLE,
        "cost_wrong_route": COST_WRONG_ROUTE,
        "logreg_C": LOGREG_C,
        "class_weight": CLASS_WEIGHT,
        "bootstrap_resamples": N_BOOTSTRAP,
    }

    for name, pred in (("embeddings", pred_te), ("tfidf", tfidf_pred), ("majority", majority)):
        acc, acc_lo, acc_hi = bootstrap_ci(yte, pred, accuracy_score)
        f1, f1_lo, f1_hi = bootstrap_ci(
            yte, pred, lambda a, b: f1_score(a, b, average="macro", zero_division=0)
        )
        results[name] = {
            "accuracy": [round(acc, 4), round(acc_lo, 4), round(acc_hi, 4)],
            "macro_f1": [round(f1, 4), round(f1_lo, 4), round(f1_hi, 4)],
        }
        print(
            f"{name:<11} acc {acc:.3f} [{acc_lo:.3f}, {acc_hi:.3f}]   "
            f"macro-F1 {f1:.3f} [{f1_lo:.3f}, {f1_hi:.3f}]"
        )

    results["per_class_test"] = classification_report(
        yte, pred_te, output_dict=True, zero_division=0
    )
    print("\n" + classification_report(yte, pred_te, zero_division=0))

    pred_va = clf.predict(Xva)
    conf_va = clf.predict_proba(Xva).max(axis=1)
    correct_va = pred_va == yva

    auto = tune_threshold(conf_va, correct_va, pred_va == "question", COST_WRONG_AUTO_HANDLE)
    route = tune_threshold(conf_va, correct_va, pred_va != "question", COST_WRONG_ROUTE)

    conf_te = clf.predict_proba(Xte).max(axis=1)
    correct_te = pred_te == yte
    acted_auto = (pred_te == "question") & (conf_te >= auto["tau"])
    acted_route = (pred_te != "question") & (conf_te >= route["tau"])
    escalated = ~(acted_auto | acted_route)

    results["gate"] = {
        "tuned_on": "val",
        "auto_handle": {
            "threshold": auto["tau"],
            "cost_ratio": COST_WRONG_AUTO_HANDLE,
            "val": auto,
        },
        "route": {"threshold": route["tau"], "cost_ratio": COST_WRONG_ROUTE, "val": route},
        "test_tier_distribution": {
            "auto_handle": round(float(acted_auto.mean()), 4),
            "route": round(float(acted_route.mean()), 4),
            "escalate": round(float(escalated.mean()), 4),
        },
        "test_precision": {
            "auto_handle": _proportion(correct_te[acted_auto]),
            "route": _proportion(correct_te[acted_route]),
        },
        "llm_calls_avoided_fraction": round(float((acted_auto | acted_route).mean()), 4),
        "test_n": {
            "auto_handle": int(acted_auto.sum()),
            "route": int(acted_route.sum()),
            "escalate": int(escalated.sum()),
        },
    }
    print(
        f"\ngate tuned on val — auto_handle tau={auto['tau']:.3f} "
        f"(wrong costs {COST_WRONG_AUTO_HANDLE:g}x an escalation), "
        f"route tau={route['tau']:.3f} (wrong costs {COST_WRONG_ROUTE:g}x)"
    )
    print(
        f"  test: auto_handle {acted_auto.mean():.1%} (n={int(acted_auto.sum())}), "
        f"route {acted_route.mean():.1%} (n={int(acted_route.sum())}), "
        f"escalate {escalated.mean():.1%}"
    )
    for label, mask in (("auto_handled", acted_auto), ("routed", acted_route)):
        stat = _proportion(correct_te[mask])
        if stat:
            print(
                f"  precision when {label:<12} {stat['value']:.3f} "
                f"[{stat['ci95'][0]:.3f}, {stat['ci95'][1]:.3f}]  (n={stat['n']})"
            )
    print(f"  LLM calls avoided: {(acted_auto | acted_route).mean():.1%} of tickets")

    MODEL_DIR.mkdir(exist_ok=True)
    with (MODEL_DIR / "triage_clf.pkl").open("wb") as f:
        pickle.dump({"clf": clf, "classes": list(clf.classes_), "embed_model": EMBED_MODEL}, f)
    (MODEL_DIR / "triage_metrics.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    (MODEL_DIR / "gate.json").write_text(
        json.dumps(
            {
                "auto_handle_threshold": auto["tau"],
                "route_threshold": route["tau"],
                "cost_wrong_auto_handle": COST_WRONG_AUTO_HANDLE,
                "cost_wrong_route": COST_WRONG_ROUTE,
                "cost_escalate": COST_ESCALATE,
                "tuned_on_split": "val",
                "embed_model": EMBED_MODEL,
                "logreg_C": LOGREG_C,
                "class_weight": CLASS_WEIGHT,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nwrote {MODEL_DIR}/triage_clf.pkl, triage_metrics.json, gate.json")


if __name__ == "__main__":
    main()
