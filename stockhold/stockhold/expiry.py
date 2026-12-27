"""Release abandoned shopping carts. Each order gets its own transaction."""

import logging
import os
from time import sleep

import psycopg

from .database import connect
from .service import finish


def expire_one(db: psycopg.Connection) -> str | None:
    """Skip orders already held by another worker or by a shipping request."""
    row = db.execute(
        """SELECT order_id FROM reservations
           WHERE status = 'reserved' AND expires_at <= statement_timestamp()
           ORDER BY expires_at, order_id
           LIMIT 1 FOR UPDATE SKIP LOCKED"""
    ).fetchone()
    if row is None:
        return None
    finish(db, row["order_id"], "expired")
    return row["order_id"]


def run(dsn: str) -> None:
    while True:
        try:
            with connect(dsn) as db:
                # Never hold a database transaction open while sleeping.
                while True:
                    with db.transaction():
                        db.execute("SET LOCAL lock_timeout = '4s'")
                        db.execute("SET LOCAL statement_timeout = '8s'")
                        expired = expire_one(db)
                    if expired is None:
                        sleep(1)
        except psycopg.OperationalError as exc:
            logging.warning("Expiry worker retrying after %s", type(exc).__name__)
            sleep(3)


if __name__ == "__main__":
    run(os.environ["DATABASE_URL"])
