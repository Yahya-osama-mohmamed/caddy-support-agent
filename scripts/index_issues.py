"""Embed the filtered corpus into the issues table so search_issues has something to search.

uv run python scripts/index_issues.py
"""

import asyncio
import json
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from support_agent.db import Issue
from support_agent.embeddings import encode_documents
from support_agent.settings import get_settings

CORPUS = Path("data/corpus/qa_pairs.jsonl")


async def main() -> None:
    items = [json.loads(line) for line in CORPUS.open(encoding="utf-8") if line.strip()]
    print(f"{len(items)} corpus pairs")

    # The searchable text is the question, not the answer: the agent is matching a new
    # user's problem against past problems, not against past solutions.
    vectors = encode_documents([f"{i['title']}\n\n{i['question'][:2000]}" for i in items])

    engine = create_async_engine(get_settings().database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as session:
        await session.execute(delete(Issue))
        session.add_all(
            [
                Issue(
                    issue_number=item["issue_number"],
                    url=item["url"],
                    title=item["title"],
                    question=item["question"][:8000],
                    answer=item["reference_answer"][:8000],
                    answered_by=item["reference_answer_author"],
                    created_at=item["created_at"],
                    embedding=vector,
                )
                for item, vector in zip(items, vectors, strict=True)
            ]
        )
        await session.commit()
        total = await session.scalar(select(func.count()).select_from(Issue))
    await engine.dispose()
    print(f"indexed {total} issues")


if __name__ == "__main__":
    asyncio.run(main())
