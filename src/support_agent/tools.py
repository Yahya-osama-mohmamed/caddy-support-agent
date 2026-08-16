"""The four tools the agent can call.

Every tool returns a string the model reads and a structured payload the caller can inspect.
Failures are values, not exceptions: a tool that raises would end the turn, and the whole
point of `escalate_to_human` always being available is that the loop has somewhere to go
when something breaks.
"""

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from support_agent import guards
from support_agent.db import Issue
from support_agent.embeddings import encode_query
from support_agent.retrieval import hybrid_search

VERSIONS_PATH = Path("data/versions.json")

# Native tool definitions. `escalate_to_human` carries no preconditions on purpose: a tool the
# model must qualify for is a tool it will fail to reach in exactly the situation it is for.
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "search_docs",
        "description": (
            "Search the Caddy documentation. Use this before answering any question about "
            "configuration or behaviour. Returns documentation sections with their URLs."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to look for, in plain words"},
                "k": {"type": "integer", "description": "How many sections to return, 1-10"},
            },
            "required": ["query", "k"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_issues",
        "description": (
            "Search resolved Caddy issues for a question like this one, with the maintainer's "
            "answer. Use it when the documentation does not directly cover the situation."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The user's problem, in plain words"},
                "k": {"type": "integer", "description": "How many issues to return, 1-5"},
            },
            "required": ["query", "k"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_version_info",
        "description": (
            "Look up a Caddy release: whether it exists, when it shipped, and what the latest "
            "stable release is. Use this instead of recalling version facts."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "version": {
                    "type": "string",
                    "description": "A version like '2.7.6', or 'latest' for the current stable",
                }
            },
            "required": ["version"],
            "additionalProperties": False,
        },
    },
    {
        "name": "escalate_to_human",
        "description": (
            "Hand the ticket to a human. Always available. Use it when the tools return "
            "nothing usable, the question needs private data, it concerns a security issue, "
            "or you would otherwise be guessing."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "Why this needs a human, in one line"}
            },
            "required": ["reason"],
            "additionalProperties": False,
        },
    },
]


@dataclass
class ToolOutcome:
    text: str
    is_error: bool = False
    escalated: bool = False
    citations: list[str] = field(default_factory=list)
    injection_flags: list[str] = field(default_factory=list)


@lru_cache(maxsize=1)
def _versions() -> dict:
    if not VERSIONS_PATH.exists():
        return {}
    return json.loads(VERSIONS_PATH.read_text(encoding="utf-8"))


async def search_docs(session: AsyncSession, query: str, k: int = 5) -> ToolOutcome:
    hits = await hybrid_search(session, query, k=max(1, min(k, 10)))
    if not hits:
        # An empty result must read as empty. Returning "no results" as prose is what lets a
        # model treat it as a soft hint and answer anyway.
        return ToolOutcome(text="NO_RESULTS: the documentation search returned nothing.")

    flags: list[str] = []
    blocks = []
    for hit in hits:
        flags.extend(guards.detect_injection(hit.content))
        blocks.append(guards.wrap_untrusted(hit.full_url, hit.content))
    return ToolOutcome(
        text="\n\n".join(blocks),
        citations=[h.full_url for h in hits],
        injection_flags=sorted(set(flags)),
    )


async def search_issues(session: AsyncSession, query: str, k: int = 3) -> ToolOutcome:
    vector = encode_query(query)
    distance = Issue.embedding.cosine_distance(vector)
    rows = (
        (await session.execute(select(Issue).order_by(distance).limit(max(1, min(k, 5)))))
        .scalars()
        .all()
    )
    if not rows:
        return ToolOutcome(text="NO_RESULTS: no similar resolved issue was found.")

    flags: list[str] = []
    blocks = []
    for issue in rows:
        combined = f"Question: {issue.question}\n\nMaintainer answer: {issue.answer}"
        flags.extend(guards.detect_injection(combined))
        blocks.append(guards.wrap_untrusted(issue.url, combined))
    return ToolOutcome(
        text="\n\n".join(blocks),
        citations=[i.url for i in rows],
        injection_flags=sorted(set(flags)),
    )


def get_version_info(version: str) -> ToolOutcome:
    data = _versions()
    if not data:
        return ToolOutcome(text="NO_RESULTS: version data is not available.", is_error=True)

    latest = data.get("latest_stable")
    if version.strip().lower() in {"latest", "current", "newest"}:
        return ToolOutcome(text=f"The latest stable Caddy release is {latest}.")

    wanted = version.strip().lstrip("v")
    match = next((r for r in data["releases"] if r["tag"].lstrip("v") == wanted), None)
    if match is None:
        return ToolOutcome(
            text=(
                f"NO_RESULTS: no Caddy release tagged {version!r} exists. "
                f"The latest stable release is {latest}."
            )
        )
    kind = "pre-release" if match["prerelease"] else "stable release"
    return ToolOutcome(
        text=(
            f"Caddy {match['tag']} is a {kind}, published {match['published_at']}. "
            f"The latest stable release is {latest}."
        ),
        citations=[match["url"]],
    )


def escalate_to_human(reason: str) -> ToolOutcome:
    return ToolOutcome(text=f"Escalated to a human. Reason: {reason}", escalated=True)
