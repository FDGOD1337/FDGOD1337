"""Run eight simultaneous HTTP requests against an idle, seeded demo warehouse."""

import argparse
import json
import os
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from desktop.transport import BASE, Client, NoRedirects
from start import ENV

TOKEN = "STOCKHOLD_OPERATOR_KEY"
LINES = [{"sku": "MIC-01", "quantity": 1}]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def request(key, path, body=None):
    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + key}
    data = json.dumps(body).encode() if body is not None else None
    req = Request(BASE + path, data=data, headers=headers)
    http = build_opener(ProxyHandler({}), NoRedirects())
    try:
        response = http.open(req, timeout=12)
    except HTTPError as error:
        response = error
    with response:
        return response.code, json.load(response)


def verify(key, order_id):
    """Check persistence without creating orders or running the seed step."""
    require(re.fullmatch(r"TEST-[A-F0-9]{24}-[0-7]", order_id), "Invalid test order ID")
    path = f"/reservations/{order_id}"
    code, order = request(key, path)
    require(
        code == 200
        and order["order_id"] == order_id
        and order["lines"] == LINES
        and order["status"] == "cancelled",
        f"Expected the cancelled test order {order_id}",
    )
    code, events = request(key, path + "/events")
    require(
        code == 200 and [e["kind"] for e in events["items"]] == ["reserved", "cancelled"],
        f"Unexpected event history for {order_id}",
    )
    print(f"{order_id} | reserved -> cancelled | history verified")


def run(key):
    api = Client(key)
    prefix = f"TEST-{secrets.token_hex(12).upper()}"
    ids = [f"{prefix}-{i}" for i in range(8)]

    def stock():
        code, item = request(key, "/inventory/MIC-01")
        require(code == 200, "Не удалось получить остаток MIC-01.")
        return item

    before = stock()
    require(before["available"] == 1, "Для проверки нужен один свободный MIC-01.")
    _, existing = api.snapshot()
    require(not any(r["order_id"] in ids for r in existing), "Test order ID already in use")
    ready = Barrier(len(ids), timeout=10)

    def post(order_id):
        ready.wait()
        code, result = request(key, "/reservations", {"order_id": order_id, "lines": LINES})
        if code == 201:
            require(result["order_id"] == order_id, "Unexpected order ID")
            return order_id
        require(
            code == 409 and result["detail"]["code"] == "insufficient_stock",
            f"Unexpected response for {order_id} (HTTP {code})",
        )
        return None

    try:
        with ThreadPoolExecutor(max_workers=len(ids)) as workers:
            winners = [winner for winner in workers.map(post, ids) if winner]
        require(len(winners) == 1, f"Expected one reservation, received {len(winners)}")
        current = stock()
        require(
            current["available"] == 0 and current["reserved"] == before["reserved"] + 1,
            "Invalid balance",
        )
        print("8 requests | 1 x HTTP 201 | 7 x HTTP 409 | 0 available")
    finally:
        # A request can commit even if the HTTP response never reaches this process.
        # The executor has joined all workers. Only cancel orders from this run.
        print(f"Checking test reservations {prefix}-0 .. {prefix}-7")
        _, orders = api.snapshot()
        for order in orders:
            if (
                order["order_id"] in ids
                and order["lines"] == LINES
                and order["status"] == "reserved"
            ):
                api.finish(order["order_id"], "cancel")
    require(stock() == before, "Stock did not return to its initial state")
    print("Reservation cancelled | 1 available")
    return winners[0]


def operator_key() -> str:
    key = os.getenv(TOKEN)
    if not key and ENV.exists():
        key = dict(line.split("=", 1) for line in ENV.read_text().splitlines() if "=" in line).get(
            TOKEN
        )
    if not key:
        raise SystemExit("Сначала запустите python start.py --server-only")
    return key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--save-winner", type=Path, help="Save the winning order ID to a new file")
    action.add_argument(
        "--verify-winner", type=Path, help="Read a saved ID and verify order history"
    )
    args = parser.parse_args()
    key = operator_key()
    if args.verify_winner:
        verify(key, args.verify_winner.read_text(encoding="ascii").strip())
        return
    if args.save_winner and args.save_winner.exists():
        parser.error("Choose a new file for the order ID")
    winner = run(key)
    if args.save_winner:
        with args.save_winner.open("x", encoding="ascii") as stream:
            stream.write(winner + "\n")


if __name__ == "__main__":
    main()
