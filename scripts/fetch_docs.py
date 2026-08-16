"""Fetch the Caddy documentation markdown at a pinned commit.

The docs are not redistributed in this repository -- caddyserver/website declares no licence
-- so this script is how anyone reproduces the index. SOURCE.json records the exact commit,
and by default this refetches *that* commit rather than the branch head. Following the branch
would make the retrieval baseline drift every time Caddy edits a page, and the CI gate would
then fail on someone else's documentation change rather than on a regression here.

    GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_docs.py            # pinned
    GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_docs.py --update   # move the pin
"""

import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path

import httpx

REPO = "caddyserver/website"
BRANCH = "master"
PREFIX = "src/docs/"
OUT_DIR = Path("data/docs")
SOURCE = OUT_DIR / "SOURCE.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--update",
        action="store_true",
        help="Move the pin to the current branch head, then re-measure the baseline",
    )
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set. Try: GITHUB_TOKEN=$(gh auth token) uv run ...")

    pinned = None
    if SOURCE.exists() and not args.update:
        pinned = json.loads(SOURCE.read_text(encoding="utf-8"))["commit"]

    client = httpx.Client(
        base_url="https://api.github.com",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=30.0,
    )

    with client:
        if pinned:
            sha = pinned
            print(f"{REPO}@{sha[:12]} (pinned by SOURCE.json)")
        else:
            head = client.get(f"/repos/{REPO}/commits/{BRANCH}")
            head.raise_for_status()
            sha = head.json()["sha"]
            print(f"{REPO}@{sha[:12]} (branch head; the pin has moved)")

        tree = client.get(f"/repos/{REPO}/git/trees/{sha}", params={"recursive": "1"})
        tree.raise_for_status()
        blobs = [
            n
            for n in tree.json()["tree"]
            if n["type"] == "blob" and n["path"].startswith(PREFIX) and n["path"].endswith(".md")
        ]
        print(f"{len(blobs)} markdown files under {PREFIX}")

        OUT_DIR.mkdir(parents=True, exist_ok=True)
        written = 0
        for node in blobs:
            rel = node["path"][len(PREFIX) :]
            dest = OUT_DIR / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            for attempt in range(4):
                r = client.get(f"/repos/{REPO}/git/blobs/{node['sha']}")
                if r.status_code >= 500:
                    time.sleep(2**attempt)
                    continue
                r.raise_for_status()
                break
            payload = r.json()
            dest.write_bytes(base64.b64decode(payload["content"]))
            written += 1

        (OUT_DIR / "SOURCE.json").write_text(
            json.dumps(
                {"repo": REPO, "branch": BRANCH, "commit": sha, "prefix": PREFIX, "files": written},
                indent=2,
            ),
            encoding="utf-8",
        )
    print(f"wrote {written} files to {OUT_DIR} (commit pinned in SOURCE.json)")


if __name__ == "__main__":
    main()
