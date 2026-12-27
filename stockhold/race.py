"""Run eight simultaneous HTTP requests against an idle, seeded demo warehouse."""

import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from desktop.transport import Client, NoRedirects
from start import ENV

URL = "http://127.0.0.1:8000/v1"
TOKEN = "STOCKHOLD_OPERATOR_KEY"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    key = os.getenv(TOKEN)
    if not key and ENV.exists():
        key = dict(line.split("=", 1) for line in ENV.read_text().splitlines() if "=" in line).get(
            TOKEN
        )
    if not key:
        raise SystemExit("Сначала запустите python start.py --server-only")
    api = Client(key)

    def stock():
        inventory, _ = api.snapshot()
        return next((item for item in inventory if item["sku"] == "MIC-01"), None)

    before = stock()
    require(before and before["available"] == 1, "Для проверки нужен один свободный MIC-01.")
    prefix = f"TEST-{secrets.token_hex(5).upper()}"
    ready = Barrier(8, timeout=10)

    def post(i):
        payload = {"order_id": f"{prefix}-{i}", "lines": [{"sku": "MIC-01", "quantity": 1}]}
        request = Request(
            URL + "/reservations",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
        )
        http = build_opener(ProxyHandler({}), NoRedirects())
        ready.wait()
        try:
            with http.open(request, timeout=12) as response:
                return response.status, json.load(response)["order_id"]
        except HTTPError as error:
            with error:
                return error.code, json.load(error)["detail"]["code"]

    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(post, range(8)))
    winners = [value for code, value in results if code == 201]
    shortages = results.count((409, "insufficient_stock"))
    try:
        require(len(winners) == 1 and shortages == 7, f"Unexpected results: {results}")
        current = stock()
        require(
            current["available"] == 0 and current["reserved"] == before["reserved"] + 1,
            "Invalid balance",
        )
        print("8 requests | 1 x HTTP 201 | 7 x HTTP 409 | 0 available")
    finally:
        for winner in winners:
            api.finish(winner, "cancel")
    require(stock() == before, "Stock did not return to its initial state")
    print("Reservation cancelled | 1 available")


if __name__ == "__main__":
    main()
