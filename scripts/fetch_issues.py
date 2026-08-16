"""Fetch closed, question-labelled Caddy issues and their comments into a raw JSONL dump.

Separate from filtering because fetching is rate-limited and slow while the filter rules
get iterated on repeatedly. Resumable: re-running skips issues already on disk.

    GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_issues.py
"""

import json
import os
import sys
import time
from pathlib import Path

import httpx

REPO = "caddyserver/caddy"
LABEL = "question :grey_question:"
OUT = Path("data/raw/caddy_issues.jsonl")

API = "https://api.github.com"


def _client() -> httpx.Client:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set. Try: GITHUB_TOKEN=$(gh auth token) uv run ...")
    return httpx.Client(
        base_url=API,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=30.0,
    )


def _get(client: httpx.Client, url: str, **params) -> httpx.Response:
    """GET, retrying on rate limits (403) and the transient 5xx the API returns under load."""
    for attempt in range(5):
        r = client.get(url, params=params)
        if r.status_code == 403 and "rate limit" in r.text.lower():
            reset = int(r.headers.get("x-ratelimit-reset", "0"))
            wait = max(reset - int(time.time()), 60)
            print(f"  rate limited, sleeping {wait}s", flush=True)
            time.sleep(wait)
            continue
        if r.status_code >= 500:
            wait = 2**attempt
            print(f"  {r.status_code} on {url}, retrying in {wait}s", flush=True)
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r
    raise RuntimeError(f"gave up after 5 attempts: {url}")


def already_fetched() -> set[int]:
    if not OUT.exists():
        return set()
    seen = set()
    with OUT.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                seen.add(json.loads(line)["issue"]["number"])
    return seen


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    seen = already_fetched()
    print(f"{len(seen)} issues already on disk")

    with _client() as client, OUT.open("a", encoding="utf-8") as out:
        page, fetched, skipped_prs = 1, 0, 0
        while True:
            r = _get(
                client,
                f"/repos/{REPO}/issues",
                state="closed",
                labels=LABEL,
                per_page=100,
                page=page,
                direction="asc",
            )
            batch = r.json()
            if not batch:
                break

            for issue in batch:
                if "pull_request" in issue:
                    skipped_prs += 1
                    continue
                num = issue["number"]
                if num in seen:
                    continue

                comments = []
                if issue["comments"]:
                    cpage = 1
                    while True:
                        cr = _get(
                            client,
                            f"/repos/{REPO}/issues/{num}/comments",
                            per_page=100,
                            page=cpage,
                        )
                        chunk = cr.json()
                        comments.extend(chunk)
                        if len(chunk) < 100:
                            break
                        cpage += 1

                out.write(json.dumps({"issue": issue, "comments": comments}) + "\n")
                out.flush()
                fetched += 1
                if fetched % 25 == 0:
                    print(f"  fetched {fetched}", flush=True)

            page += 1

    print(f"done: {fetched} new issues, {skipped_prs} pull requests skipped -> {OUT}")


if __name__ == "__main__":
    main()
