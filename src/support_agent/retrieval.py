"""Retrieval over the documentation chunks.

Dense search was the baseline. The lexical arm and the fusion below were added because the
baseline's failure analysis attributed 41% of complete misses to identifier tokens that were
present in both query and target but unranked — not because hybrid search is conventional.
Each addition's measured delta is in RESULTS.md.
"""

import re
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from support_agent.db import DocChunk
from support_agent.embeddings import encode_query

# Issue text is mostly logs and config. Terms are ORed rather than ANDed because a 700-character
# question shares few exact terms with any single documentation section, and an AND query over
# it matches nothing at all.
TERM = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
MAX_TERMS = 40


def matches_target(hit: "Hit", target: dict) -> bool:
    """Does this hit satisfy a ground-truth target?

    Targets are (url, anchor) rather than chunk ids so the evaluation survives reindexing.
    A null anchor means the citation named a page, so any chunk from it counts.
    """
    if hit.url.rstrip("/") != target["url"].rstrip("/"):
        return False
    return target["anchor"] is None or hit.anchor == target["anchor"]


@dataclass
class Hit:
    chunk_id: int
    url: str
    anchor: str | None
    heading_path: str
    content: str
    score: float

    @property
    def full_url(self) -> str:
        return f"{self.url}#{self.anchor}" if self.anchor else self.url


async def dense_search(session: AsyncSession, query: str, k: int = 8) -> list[Hit]:
    vec = encode_query(query)
    # Vectors are L2-normalised at index time, so cosine distance ordering is exact here.
    distance = DocChunk.embedding.cosine_distance(vec)
    rows = (
        await session.execute(
            select(DocChunk, distance.label("distance")).order_by(distance).limit(k)
        )
    ).all()
    return [Hit(c.id, c.url, c.anchor, c.heading_path, c.content, 1.0 - float(d)) for c, d in rows]


def _tsquery(query: str) -> str:
    seen, terms = set(), []
    for match in TERM.finditer(query):
        token = match.group(0).lower()
        if token not in seen:
            seen.add(token)
            terms.append(token)
        if len(terms) >= MAX_TERMS:
            break
    return " | ".join(terms)


async def lexical_search(session: AsyncSession, query: str, k: int = 8) -> list[Hit]:
    """Full-text ranking through the GIN index Postgres already provides."""
    tsq = _tsquery(query)
    if not tsq:
        return []
    sql = text(
        """
        SELECT id, url, anchor, heading_path, content,
               ts_rank_cd(to_tsvector('english', content), query) AS rank
        FROM doc_chunks, to_tsquery('english', :q) AS query
        WHERE to_tsvector('english', content) @@ query
        ORDER BY rank DESC
        LIMIT :k
        """
    )
    rows = (await session.execute(sql, {"q": tsq, "k": k})).all()
    return [Hit(r.id, r.url, r.anchor, r.heading_path, r.content, float(r.rank)) for r in rows]


async def hybrid_search(session: AsyncSession, query: str, k: int = 8, rrf_k: int = 60):
    """Reciprocal rank fusion of the dense and lexical arms.

    RRF combines by rank rather than score, which matters here because cosine similarity and
    ts_rank_cd are not on comparable scales and normalising them would need a tuned weight
    fitted on the same small evaluation set the result is reported on.
    """
    dense, lexical = (
        await dense_search(session, query, k=k * 3),
        await lexical_search(session, query, k=k * 3),
    )
    scores: dict[int, float] = {}
    hits: dict[int, Hit] = {}
    for ranked in (dense, lexical):
        for rank, hit in enumerate(ranked, start=1):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (rrf_k + rank)
            hits.setdefault(hit.chunk_id, hit)
    top = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:k]
    return [
        Hit(
            hits[cid].chunk_id,
            hits[cid].url,
            hits[cid].anchor,
            hits[cid].heading_path,
            hits[cid].content,
            score,
        )
        for cid, score in top
    ]
