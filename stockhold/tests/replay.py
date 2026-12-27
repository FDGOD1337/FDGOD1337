"""Exercise retries and competing orders against a disposable demo server."""

import argparse
import secrets
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from statistics import median
from time import perf_counter

from race import operator_key, request, require

CLIENTS = 8
KITS = 16
BUYERS = 64


def simulate(key: str) -> None:
    """Each buyer sends the same order twice. A kit has one mic and two cables."""
    batch = secrets.token_hex(6).upper()
    mic, cable = f"MIC-{batch}", f"XLR-{batch}"

    def call(path, body=None, expected=200):
        code, data = request(key, path, body)
        require(code == expected, f"{path}: expected {expected}, got {code}")
        return data

    for sku, units in [(mic, 1), (cable, 2)]:
        receipt = {"receipt_id": f"IN-{sku}", "sku": sku, "name": sku, "quantity": KITS * units}
        created = call("/receipts", receipt, 201)
        require(call("/receipts", receipt) == created, "Receipt replay changed the document")

    def book(attempt):
        # Reverse the lines and combine the two cables on the duplicate request.
        buyer, retry = divmod(attempt, 2)
        order_id = f"STORE-{batch}-{buyer}"
        lines = [{"sku": mic, "quantity": 1}]
        if retry:
            lines.insert(0, {"sku": cable, "quantity": 2})
        else:
            lines.extend([{"sku": cable, "quantity": 1}] * 2)
        start = perf_counter()
        code, body = request(key, "/reservations", {"order_id": order_id, "lines": lines})
        elapsed = (perf_counter() - start) * 1000
        if code == 409:
            require(body["detail"]["code"] == "insufficient_stock", "Incorrect conflict")
        else:
            require(code in (200, 201) and body["order_id"] == order_id, "Unexpected booking")
        return order_id, code, elapsed

    responses = defaultdict(list)
    durations = []
    with ThreadPoolExecutor(max_workers=CLIENTS) as workers:
        for order_id, code, elapsed in workers.map(book, range(BUYERS * 2)):
            responses[order_id].append(code)
            durations.append(elapsed)
    patterns = Counter(tuple(sorted(pair)) for pair in responses.values())
    require(patterns == {(200, 201): KITS, (409, 409): BUYERS - KITS}, f"Bad outcomes: {patterns}")
    winners = sorted(order_id for order_id, codes in responses.items() if 201 in codes)
    durations.sort()
    print(
        f"{CLIENTS} clients | {BUYERS} carts x 2 | {KITS} created | {KITS} replays | "
        f"{2 * (BUYERS - KITS)} stock conflicts"
    )
    print(
        f"Reservation HTTP round trips | p50 {median(durations):.1f} ms | "
        f"p95 {durations[ceil(0.95 * len(durations)) - 1]:.1f} ms"
    )

    def finish(index):
        order_id = winners[index]
        action, state = ("cancel", "cancelled") if index % 4 == 0 else ("ship", "shipped")
        path = f"/reservations/{order_id}"
        first = call(f"{path}/{action}", {})
        require(first["status"] == state, "Wrong final state")
        require(call(f"{path}/{action}", {}) == first, "Duplicate finish changed the order")
        history = call(path + "/events")["items"]
        require([e["kind"] for e in history] == ["reserved", state], "Incorrect event count")
        return state

    with ThreadPoolExecutor(max_workers=CLIENTS) as workers:
        outcomes = Counter(workers.map(finish, range(KITS)))
    require(outcomes == {"shipped": 12, "cancelled": 4}, "Unexpected completion totals")
    for sku, count in [(mic, 4), (cable, 8)]:
        item = call(f"/inventory/{sku}")
        require(
            item["reserved"] == 0 and item["available"] == item["on_hand"] == count,
            f"Incorrect balances for {sku}",
        )
    require(call("/audit")["items"] == [], "Inventory does not match the documents")
    print("12 shipped | 4 cancelled | 4 microphones and 8 cables available | audit clean")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--demo",
        action="store_true",
        required=True,
        help="Write synthetic receipts and orders to a disposable local warehouse",
    )
    parser.parse_args()
    simulate(operator_key())
