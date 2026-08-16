"""Start a local Postgres with pgvector and write its URL to .env.

Docker is the documented deployment path (docker-compose.yml), but this machine has no Docker
daemon, and pgserver ships a real Postgres plus pgvector as a Python package. Same engine,
same extension, no system install — so the measured numbers come from actual Postgres rather
than a stand-in.

    uv run python scripts/db_up.py
"""

import asyncio
import re
from pathlib import Path

import asyncpg
import pgserver

PGDATA = Path("data/pgdata").absolute()
DB_NAME = "support_agent"
ENV_FILE = Path(".env")


def main() -> None:
    PGDATA.mkdir(parents=True, exist_ok=True)
    server = pgserver.get_server(str(PGDATA), cleanup_mode=None)
    uri = server.get_uri()
    print(f"postgres up: {uri}")

    existing = server.psql(f"SELECT 1 FROM pg_database WHERE datname='{DB_NAME}';")
    if "1 row" not in existing:
        server.psql(f"CREATE DATABASE {DB_NAME};")
        print(f"created database {DB_NAME}")

    db_uri = server.get_uri(database=DB_NAME)

    async def enable_vector() -> str:
        conn = await asyncpg.connect(db_uri)
        try:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            return await conn.fetchval(
                "SELECT extversion FROM pg_extension WHERE extname='vector';"
            )
        finally:
            await conn.close()

    print(f"pgvector: {asyncio.run(enable_vector())}")

    async_url = db_uri.replace("postgresql://", "postgresql+asyncpg://")
    sync_url = db_uri

    lines = []
    if ENV_FILE.exists():
        lines = [
            ln
            for ln in ENV_FILE.read_text(encoding="utf-8").splitlines()
            if not re.match(r"^(DATABASE_URL|DATABASE_URL_SYNC)=", ln)
        ]
    lines += [f"DATABASE_URL={async_url}", f"DATABASE_URL_SYNC={sync_url}"]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote DATABASE_URL to {ENV_FILE}")


if __name__ == "__main__":
    main()
