"""Fetch the Caddy documentation markdown at a pinned commit.

The commit SHA is recorded alongside the files: the docs are a moving target, and a retrieval
metric measured against unspecified content cannot be reproduced or defended.

    GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_docs.py
"""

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


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set. Try: GITHUB_TOKEN=$(gh auth token) uv run ...")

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
        head = client.get(f"/repos/{REPO}/commits/{BRANCH}")
        head.raise_for_status()
        sha = head.json()["sha"]
        print(f"{REPO}@{sha[:12]}")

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
