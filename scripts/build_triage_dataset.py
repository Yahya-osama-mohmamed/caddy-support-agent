"""Build the triage classification dataset from maintainer-assigned Caddy labels.

The split is temporal, not random. The deployed classifier sees tickets filed after the ones
it trained on, so a random split would let it interpolate within topics that recur across a
period and report a number the deployment will not reproduce.

    uv run python scripts/build_triage_dataset.py
"""

import json
from collections import Counter
from pathlib import Path

RAW = Path("data/raw/caddy_all_issues.jsonl")
OUT_DIR = Path("data/triage")

# Caddy's own kind labels. Topic labels do not exist in this repo, so category means
# "what kind of ticket is this", which is the routing decision triage actually makes.
KIND = {
    "bug :lady_beetle:": "bug",
    "feature :gear:": "feature",
    "question :grey_question:": "question",
    "documentation :books:": "documentation",
}

# Body text beyond this is overwhelmingly log dumps and stack traces; the embedding model
# truncates at 512 tokens regardless, so this only bounds memory.
MAX_BODY_CHARS = 4000

TRAIN_FRAC, VAL_FRAC = 0.6, 0.2


def main() -> None:
    rows = [json.loads(line) for line in RAW.open(encoding="utf-8") if line.strip()]

    examples, dropped = [], Counter()
    for r in rows:
        kinds = sorted({KIND[lbl] for lbl in r["labels"] if lbl in KIND})
        if not kinds:
            dropped["no_kind_label"] += 1
            continue
        if len(kinds) > 1:
            dropped["multiple_kind_labels"] += 1
            continue
        text = f"{r['title']}\n\n{r['body'][:MAX_BODY_CHARS]}".strip()
        if len(text) < 30:
            dropped["text_too_short"] += 1
            continue
        examples.append(
            {
                "number": r["number"],
                "created_at": r["created_at"],
                "text": text,
                "label": kinds[0],
            }
        )

    examples.sort(key=lambda e: e["created_at"])
    n = len(examples)
    i_train, i_val = int(n * TRAIN_FRAC), int(n * (TRAIN_FRAC + VAL_FRAC))
    splits = {
        "train": examples[:i_train],
        "val": examples[i_train:i_val],
        "test": examples[i_val:],
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, items in splits.items():
        with (OUT_DIR / f"{name}.jsonl").open("w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item) + "\n")

    print(f"labelled examples: {n}")
    for reason, count in dropped.most_common():
        print(f"  dropped {reason:<22} {count:>5}")
    for name, items in splits.items():
        dist = Counter(e["label"] for e in items)
        span = f"{items[0]['created_at'][:7]}..{items[-1]['created_at'][:7]}"
        print(f"  {name:<5} n={len(items):<5} {span}  {dict(dist.most_common())}")


if __name__ == "__main__":
    main()
