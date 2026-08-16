"""add full-text index on doc_chunks

Added because the baseline failure analysis found that 41% of complete retrieval misses had
an identifier token present in both the query and the target chunk that dense retrieval did
not rank. See RESULTS.md.

The index is functional on to_tsvector(...), which Alembic autogenerate cannot render, so
this migration is hand-written.

Revision ID: b2c3d4e5f601
Revises: 5a1a1987ef25
Create Date: 2026-08-16
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b2c3d4e5f601"
down_revision: str | Sequence[str] | None = "5a1a1987ef25"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(
        "CREATE INDEX ix_doc_chunks_fts ON doc_chunks "
        "USING gin (to_tsvector('english', content))"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP INDEX IF EXISTS ix_doc_chunks_fts")
