"""PostgreSQL connection and health verification."""

from __future__ import annotations

import os

import psycopg


def get_database_url() -> str | None:
    """Return configured DATABASE_URL, or None if not set."""
    url = os.environ.get("DATABASE_URL", "").strip()
    return url or None


def verify_postgres_connection(dsn: str) -> None:
    """Verify PostgreSQL connectivity; raises RuntimeError on failure."""
    try:
        with psycopg.connect(dsn, connect_timeout=5) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
    except Exception as exc:
        raise RuntimeError(f"PostgreSQL connection failed: {exc}") from exc
