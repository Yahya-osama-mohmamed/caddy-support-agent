"""Chunk the Caddy docs, embed them, and load them into Postgres.

    uv run python scripts/index_docs.py
"""

import asyncio
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from support_agent.chunking import chunk_docs
from support_agent.db import DocChunk
from support_agent.embeddings import encode_documents
from support_agent.settings import get_settings

DOCS_ROOT = Path("data/docs/markdown")


async def main() -> None:
    chunks = chunk_docs(DOCS_ROOT)
    sizes = sorted(len(c.content) for c in chunks)
    print(f"{len(chunks)} chunks from {len(set(c.doc_path for c in chunks))} files")
    print(
        f"chunk chars: median {sizes[len(sizes) // 2]}, "
        f"p90 {sizes[int(len(sizes) * 0.9)]}, max {sizes[-1]}"
    )

    print("embedding...")
    vectors = encode_documents([c.content for c in chunks], batch_size=16)

    engine = create_async_engine(get_settings().database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as session:
        await session.execute(delete(DocChunk))
        session.add_all(
            [
                DocChunk(
                    doc_path=c.doc_path,
                    url=c.url,
                    anchor=c.anchor,
                    heading_path=c.heading_path,
                    content=c.content,
                    n_tokens=c.n_tokens,
                    embedding=vec,
                )
                for c, vec in zip(chunks, vectors, strict=True)
            ]
        )
        await session.commit()
        total = await session.scalar(select(func.count()).select_from(DocChunk))
    await engine.dispose()
    print(f"indexed {total} chunks")


if __name__ == "__main__":
    asyncio.run(main())
