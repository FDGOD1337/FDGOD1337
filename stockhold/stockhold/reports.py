"""Read models for the desktop and for independent inventory reconciliation."""

from psycopg import Connection

from . import service

# The desktop displays a small single warehouse. Never truncate a total silently.
DASHBOARD_LIMIT = 2000


def dashboard(db: Connection) -> dict:
    db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    inventory = service.inventory(db, DASHBOARD_LIMIT + 1, 0)
    orders = service.orders(db, DASHBOARD_LIMIT + 1, 0, None)
    if max(len(inventory), len(orders)) > DASHBOARD_LIMIT:
        raise service.Rejected(
            "dashboard_limit",
            "Более 2000 товаров или заказов. Используйте постраничные списки API.",
        )
    return {"inventory": inventory, "orders": orders}


def discrepancies(db: Connection, limit: int, offset: int) -> list[dict]:
    """Rebuild the expected balance using only receipts and the order ledger."""
    return db.execute(
        """
        WITH incoming AS (
            SELECT sku, sum(quantity) AS received FROM receipts GROUP BY sku
        ), outgoing AS (
            SELECT l.sku,
                   sum(l.quantity) FILTER (WHERE r.status = 'shipped') AS shipped,
                   sum(l.quantity) FILTER (WHERE r.status = 'reserved') AS held
            FROM reservation_lines l JOIN reservations r USING (order_id)
            GROUP BY l.sku
        ), balances AS (
            SELECT i.sku, i.on_hand, i.reserved,
                   coalesce(received, 0) - coalesce(shipped, 0) AS expected_on_hand,
                   coalesce(held, 0) AS expected_reserved
            FROM inventory i
            LEFT JOIN incoming USING (sku)
            LEFT JOIN outgoing USING (sku)
        )
        SELECT * FROM balances
        WHERE on_hand <> expected_on_hand OR reserved <> expected_reserved
        ORDER BY sku LIMIT %s OFFSET %s
        """,
        (limit, offset),
    ).fetchall()
