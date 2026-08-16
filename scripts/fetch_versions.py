"""Fetch Caddy's released versions so get_version_info answers from facts, not recall.

Version questions are the ones a language model is most likely to answer confidently and
wrongly, because release dates are exactly the kind of detail that drifts. This writes them
to disk so the tool has a source.

    GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_versions.py
"""

import json
import os
import sys
from pathlib import Path

import httpx

OUT = Path("data/versions.json")


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set. Try: GITHUB_TOKEN=$(gh auth token) uv run ...")

    releases = []
    with httpx.Client(
        base_url="https://api.github.com",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
        timeout=30.0,
    ) as client:
        page = 1
        while True:
            r = client.get(
                "/repos/caddyserver/caddy/releases", params={"per_page": 100, "page": page}
            )
            r.raise_for_status()
            batch = r.json()
            if not batch:
                break
            for release in batch:
                releases.append(
                    {
                        "tag": release["tag_name"],
                        "published_at": release.get("published_at"),
                        "prerelease": release["prerelease"],
                        "url": release["html_url"],
                    }
                )
            page += 1

    releases.sort(key=lambda r: r["published_at"] or "", reverse=True)
    stable = [r for r in releases if not r["prerelease"]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "source": "https://api.github.com/repos/caddyserver/caddy/releases",
                "n_releases": len(releases),
                "latest_stable": stable[0]["tag"] if stable else None,
                "releases": releases,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"{len(releases)} releases, latest stable {stable[0]['tag'] if stable else 'n/a'}")


if __name__ == "__main__":
    main()
