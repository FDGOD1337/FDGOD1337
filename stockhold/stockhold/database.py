"""PostgreSQL connection settings and transactional, forward-only migrations."""

import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

SQL = Path(__file__).resolve().parents[1] / "sql"


OPTIONS = {"row_factory": dict_row, "connect_timeout": 4, "application_name": "stockhold"}


def connect(dsn: str) -> psycopg.Connection:
    return psycopg.connect(dsn, **OPTIONS)


def api_pool(dsn: str) -> ConnectionPool:
    """Bound the number of sessions per API process and fail fast under overload."""
    return ConnectionPool(
        dsn,
        kwargs=OPTIONS,
        open=False,
        min_size=0,
        max_size=8,
        max_waiting=16,
        timeout=4,
        check=ConnectionPool.check_connection,
    )


def migrate(dsn: str) -> None:
    with connect(dsn) as db:
        # Both the migration and its version marker commit together.
        db.execute("SELECT pg_advisory_xact_lock(7780211)")
        db.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version text PRIMARY KEY, applied_at timestamptz DEFAULT now())"
        )
        applied = {r["version"] for r in db.execute("SELECT version FROM schema_migrations")}
        scripts = sorted(SQL.glob("[0-9]*.sql"))
        if not scripts or not applied.issubset({file.name for file in scripts}):
            raise RuntimeError("Проверьте версии SQL-миграций и приложения")
        for file in scripts:
            if file.name not in applied:
                db.execute(file.read_text(encoding="utf-8"))
                db.execute("INSERT INTO schema_migrations(version) VALUES (%s)", (file.name,))


if __name__ == "__main__":
    migrate(os.environ["DATABASE_URL"])
