"""Fetch every closed Caddy issue's title, body and labels for the triage training set.

Comments are deliberately not fetched: the classifier sees only what a ticket carries on
arrival, and pulling ~4,400 comment threads would cost an order of magnitude more requests
for data the model must not have at inference time.

    GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_all_issues.py
"""

import json
import os
import sys
import time
from pathlib import Path

import httpx

REPO = "caddyserver/caddy"
OUT = Path("data/raw/caddy_all_issues.jsonl")


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set. Try: GITHUB_TOKEN=$(gh auth token) uv run ...")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    seen: set[int] = set()
    if OUT.exists():
        with OUT.open(encoding="utf-8") as f:
            seen = {json.loads(line)["number"] for line in f if line.strip()}
    print(f"{len(seen)} issues already on disk")

    client = httpx.Client(
        base_url="https://api.github.com",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=30.0,
    )

    written, prs, page = 0, 0, 1
    with client, OUT.open("a", encoding="utf-8") as out:
        while True:
            for attempt in range(5):
                r = client.get(
                    f"/repos/{REPO}/issues",
                    params={"state": "closed", "per_page": 100, "page": page, "direction": "asc"},
                )
                if r.status_code >= 500:
                    time.sleep(2**attempt)
                    continue
                r.raise_for_status()
                break
            batch = r.json()
            if not batch:
                break

            for issue in batch:
                if "pull_request" in issue:
                    prs += 1
                    continue
                if issue["number"] in seen:
                    continue
                out.write(
                    json.dumps(
                        {
                            "number": issue["number"],
                            "title": issue["title"],
                            "body": issue.get("body") or "",
                            "labels": [lbl["name"] for lbl in issue["labels"]],
                            "created_at": issue["created_at"],
                            "state_reason": issue.get("state_reason"),
                        }
                    )
                    + "\n"
                )
                written += 1
            if page % 10 == 0:
                print(f"  page {page}, {written} issues", flush=True)
            page += 1

    print(f"done: {written} issues written, {prs} pull requests skipped -> {OUT}")


if __name__ == "__main__":
    main()
