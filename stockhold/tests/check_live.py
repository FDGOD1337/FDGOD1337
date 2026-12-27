"""Exercise the running API and expiry worker on a disposable CI database."""

import os
import secrets
import time

from race import TOKEN, request, require
from start import ENV


def main():
    key = os.getenv(TOKEN)
    if not key and ENV.exists():
        key = dict(line.split("=", 1) for line in ENV.read_text().splitlines() if "=" in line).get(
            TOKEN
        )
    require(key, "Missing operator key")

    def call(path, body=None, expected=200):
        code, result = request(key, path, body)
        require(code == expected, f"{path}: expected HTTP {expected}, got {code}")
        return result

    sku = "CI-" + secrets.token_hex(10).upper()
    receipt = {"receipt_id": f"IN-{sku}", "sku": sku, "name": "CI expiry check", "quantity": 1}
    call("/receipts", receipt, 201)
    lines = [{"sku": sku, "quantity": 1}]

    # Prove contention separately so a slow CI runner cannot miss the one-second hold.
    hold = f"HOLD-{sku}"
    call("/reservations", {"order_id": hold, "lines": lines}, 201)
    conflict = call("/reservations", {"order_id": f"OTHER-{sku}", "lines": lines}, 409)
    require(conflict["detail"]["code"] == "insufficient_stock", "Wrong conflict reason")
    call(f"/reservations/{hold}/cancel", {})

    order_id = f"TTL-{sku}"
    order = {"order_id": order_id, "lines": lines, "ttl_seconds": 1}
    created = call("/reservations", order, 201)
    require(created["status"] == "reserved" and created["expires_at"], "Missing timed hold")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        snapshot = call("/dashboard")
        orders = {row["order_id"]: row for row in snapshot["orders"]}
        if orders[order_id]["status"] == "expired":
            break
        time.sleep(0.25)
    else:
        raise RuntimeError("Reservation did not expire within 15 seconds")

    item = next(row for row in snapshot["inventory"] if row["sku"] == sku)
    require(
        (item["on_hand"], item["reserved"], item["available"]) == (1, 0, 1), "Stock not released"
    )
    events = call(f"/reservations/{order_id}/events")["items"]
    require([e["kind"] for e in events] == ["reserved", "expired"], "Unexpected history")
    require(call("/audit")["items"] == [], "Inventory audit found discrepancies")
    print("HTTP 409 | reserved -> expired | 1 available | audit clean")


if __name__ == "__main__":
    main()
