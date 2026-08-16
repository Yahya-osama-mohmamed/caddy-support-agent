"""Database schema and session handling. One Postgres holds both the tickets and the vectors."""

from collections.abc import AsyncIterator
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Float, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from support_agent.settings import get_settings


class Base(DeclarativeBase):
    pass


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Idempotency key supplied by the client; the unique constraint is what makes a retried
    # POST return the original decision instead of paying for a second classification.
    client_request_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)

    subject: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)

    category: Mapped[str] = mapped_column(String(32))
    priority: Mapped[str] = mapped_column(String(16))
    action: Mapped[str] = mapped_column(String(16))
    tier: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[float] = mapped_column(Float)
    extracted: Mapped[dict] = mapped_column(JSONB, default=dict)
    escalation_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)

    latency_ms: Mapped[float] = mapped_column(Float)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DocChunk(Base):
    __tablename__ = "doc_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doc_path: Mapped[str] = mapped_column(String(256), index=True)
    url: Mapped[str] = mapped_column(String(512))
    anchor: Mapped[str | None] = mapped_column(String(256), nullable=True)
    heading_path: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    n_tokens: Mapped[int] = mapped_column(Integer)
    embedding: Mapped[list[float]] = mapped_column(Vector(384))


class Issue(Base):
    """A resolved question from the corpus, searchable as precedent by the agent."""

    __tablename__ = "issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    issue_number: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    url: Mapped[str] = mapped_column(String(512))
    title: Mapped[str] = mapped_column(Text)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    answered_by: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[str] = mapped_column(String(32))
    embedding: Mapped[list[float]] = mapped_column(Vector(384))


_engine = None
_sessionmaker = None


def get_engine():
    global _engine, _sessionmaker
    if _engine is None:
        _engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


async def get_session() -> AsyncIterator[AsyncSession]:
    get_engine()
    async with _sessionmaker() as session:
        yield session
