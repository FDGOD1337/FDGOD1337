"""All operations use the caller's transaction. No in-process locks or caches."""

from typing import Literal

from psycopg import Connection

from .models import Line, Order, Receipt


class Rejected(Exception):
    def __init__(self, code: str, message: str, status: int = 409):
        self.code = code
        self.message = message
        self.status = status
        super().__init__(message)


def receive(db: Connection, receipt: Receipt) -> tuple[dict, bool]:
    db.execute(
        "INSERT INTO inventory (sku, name) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        (receipt.sku, receipt.name),
    )
    item = db.execute(
        "SELECT name FROM inventory WHERE sku = %s FOR NO KEY UPDATE", (receipt.sku,)
    ).fetchone()
    if item["name"] != receipt.name:
        raise Rejected("sku_name_mismatch", "У этого артикула уже есть другое название")

    saved = db.execute(
        """INSERT INTO receipts (receipt_id, sku, quantity) VALUES (%s, %s, %s)
           ON CONFLICT DO NOTHING RETURNING *""",
        (receipt.receipt_id, receipt.sku, receipt.quantity),
    ).fetchone()
    if saved is None:
        previous = db.execute(
            "SELECT * FROM receipts WHERE receipt_id = %s", (receipt.receipt_id,)
        ).fetchone()
        if (previous["sku"], previous["quantity"]) != (receipt.sku, receipt.quantity):
            raise Rejected("receipt_mismatch", "Этот номер поставки уже использован")
        return previous, False
    db.execute(
        "UPDATE inventory SET on_hand = on_hand + %s WHERE sku = %s",
        (receipt.quantity, receipt.sku),
    )
    return saved, True


def inventory(db: Connection, limit: int, offset: int) -> list[dict]:
    return db.execute(
        "SELECT * FROM inventory ORDER BY sku LIMIT %s OFFSET %s", (limit, offset)
    ).fetchall()


def get_item(db: Connection, sku: str) -> dict:
    item = db.execute("SELECT * FROM inventory WHERE sku = %s", (sku,)).fetchone()
    if not item:
        raise Rejected("unknown_sku", f"Артикул {sku} не найден", 404)
    return item


def get_order(db: Connection, order_id: str, *, lock: bool = False) -> dict:
    query = "SELECT * FROM reservations WHERE order_id = %s"
    if lock:
        query += " FOR UPDATE"
    order = db.execute(query, (order_id,)).fetchone()
    if not order:
        raise Rejected("unknown_order", "Заказ не найден", 404)
    # Lines are immutable once the reservation is committed.
    order["lines"] = db.execute(
        "SELECT sku, quantity FROM reservation_lines WHERE order_id = %s ORDER BY sku",
        (order_id,),
    ).fetchall()
    return order


def orders(db: Connection, limit: int, offset: int, status: str | None) -> list[dict]:
    return db.execute(
        """SELECT r.*, (
               SELECT jsonb_agg(jsonb_build_object('sku', sku, 'quantity', quantity) ORDER BY sku)
               FROM reservation_lines l WHERE l.order_id = r.order_id
           ) AS lines
           FROM reservations r WHERE (%s::text IS NULL OR status = %s)
           ORDER BY updated_at DESC, order_id LIMIT %s OFFSET %s""",
        (status, status, limit, offset),
    ).fetchall()


def events(db: Connection, order_id: str) -> list[dict]:
    rows = db.execute(
        """SELECT kind, occurred_at FROM order_events
           WHERE order_id = %s ORDER BY event_id""",
        (order_id,),
    ).fetchall()
    if not rows:
        raise Rejected("unknown_order", "Заказ не найден", 404)
    return rows


def lock_items(db: Connection, lines: list[Line]) -> dict[str, dict]:
    # Every path locks inventory in the same order, even for reversed cart lines.
    rows = db.execute(
        """SELECT sku, available FROM inventory
           WHERE sku = ANY(%s) ORDER BY sku FOR NO KEY UPDATE""",
        ([line.sku for line in lines],),
    )
    return {row["sku"]: row for row in rows}


def record(db: Connection, order_id: str, kind: str) -> None:
    db.execute("INSERT INTO order_events (order_id, kind) VALUES (%s, %s)", (order_id, kind))


def reserve(db: Connection, order: Order) -> tuple[dict, bool]:
    created = db.execute(
        """INSERT INTO reservations (order_id) VALUES (%s)
           ON CONFLICT DO NOTHING RETURNING order_id""",
        (order.order_id,),
    ).fetchone()
    if not created:
        existing = get_order(db, order.order_id, lock=True)
        old = {line["sku"]: line["quantity"] for line in existing["lines"]}
        if existing["ttl_seconds"] != order.ttl_seconds or old != {
            line.sku: line.quantity for line in order.lines
        }:
            raise Rejected(
                "order_mismatch", "Этот номер заказа уже использован с другим составом или сроком"
            )
        return existing, False

    items = lock_items(db, order.lines)
    for line in order.lines:
        item = items.get(line.sku)
        if not item:
            raise Rejected("unknown_sku", f"Артикул {line.sku} не найден", 404)
        if item["available"] < line.quantity:
            raise Rejected(
                "insufficient_stock",
                f"{line.sku} — доступно {item['available']}, запрошено {line.quantity}",
            )
    with db.cursor() as cur:
        cur.executemany(
            "INSERT INTO reservation_lines (order_id, sku, quantity) VALUES (%s, %s, %s)",
            [(order.order_id, line.sku, line.quantity) for line in order.lines],
        )
    db.execute(
        """UPDATE inventory i SET reserved = reserved + l.quantity
           FROM reservation_lines l WHERE i.sku = l.sku AND l.order_id = %s""",
        (order.order_id,),
    )
    if order.ttl_seconds is not None:
        # Start the countdown after any wait for the inventory locks.
        db.execute(
            """UPDATE reservations SET ttl_seconds = %s,
                   expires_at = clock_timestamp() + make_interval(secs => %s)
               WHERE order_id = %s""",
            (order.ttl_seconds, order.ttl_seconds, order.order_id),
        )
    record(db, order.order_id, "reserved")
    return get_order(db, order.order_id), True


def finish(
    db: Connection, order_id: str, target: Literal["shipped", "cancelled", "expired"]
) -> dict:
    order = get_order(db, order_id, lock=True)
    if order["status"] == target:
        return order
    if order["status"] != "reserved":
        raise Rejected("already_closed", "Заказ уже закрыт другим действием")
    lock_items(db, [Line(**row) for row in order["lines"]])
    if order["expires_at"] is not None:
        # Check the database clock after acquiring all locks, even if the worker is down.
        due = db.execute(
            "SELECT clock_timestamp() >= %s AS due", (order["expires_at"],)
        ).fetchone()["due"]
        if due and target != "expired":
            raise Rejected("expired", "Срок резерва истёк. Обновите список заказов.")
        if not due and target == "expired":
            raise Rejected("not_due", "Срок резерва ещё не истёк")
    elif target == "expired":
        raise Rejected("not_due", "У резерва нет срока окончания")
    db.execute(
        """UPDATE inventory i SET
               reserved = i.reserved - l.quantity,
               on_hand = i.on_hand - CASE WHEN %s THEN l.quantity ELSE 0 END
           FROM reservation_lines l WHERE i.sku = l.sku AND l.order_id = %s""",
        (target == "shipped", order_id),
    )
    db.execute(
        "UPDATE reservations SET status = %s, updated_at = clock_timestamp() WHERE order_id = %s",
        (target, order_id),
    )
    record(db, order_id, target)
    return get_order(db, order_id)
