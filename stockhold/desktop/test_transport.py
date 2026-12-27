"""Run with python -m unittest discover -s desktop. No GUI or real key required."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

from sample import snapshot
from transport import Client, ClientError, order_lines


class Orders(TestCase):
    def test_quantity_validation(self):
        for raw in ("", "-1", "1.5", "1000001", "0", "item"):
            with self.subTest(raw=raw), self.assertRaises(ClientError):
                order_lines("WEB-108", {"MIC-01": raw})
        with self.assertRaises(ClientError):
            order_lines("../web", {"MIC-01": "2"})
        order = order_lines("WEB-108", {"MIC-01": "2", "ARM-02": "0", "USB-05": ""})
        self.assertEqual(
            order, {"order_id": "WEB-108", "lines": [{"sku": "MIC-01", "quantity": 2}]}
        )

    def test_sample_stock_matches_orders(self):
        stock, orders = snapshot()
        for item in stock:
            quantity = sum(
                line["quantity"]
                for order in orders
                if order["status"] == "reserved"
                for line in order["lines"]
                if line["sku"] == item["sku"]
            )
            self.assertEqual(item["reserved"], quantity)
            self.assertEqual(item["available"], item["on_hand"] - quantity)


class LocalAPI(TestCase):
    def setUp(self):
        calls = self.calls = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                calls.append((self.path, self.headers.get("Authorization")))
                self.send_response(200)
                self.end_headers()
                first = self.path == "/v1/inventory?limit=200&offset=0"
                self.wfile.write(
                    json.dumps(
                        {"items": [{"sku": str(i)} for i in range(200)] if first else []}
                    ).encode()
                )

            def do_POST(self):
                calls.append((self.path, self.headers.get("Authorization")))
                if self.path == "/v1/reservations":
                    self.send_response(409)
                    self.end_headers()
                    self.wfile.write(b'{"detail":{"message":"No stock"}}')
                    return
                self.send_response(302)
                self.send_header("Location", "/redirected")
                self.end_headers()

        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.enterContext(patch("transport.BASE", f"http://127.0.0.1:{server.server_port}/v1"))
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.client = Client("example")

    def test_pagination_and_auth(self):
        self.assertEqual(self.client.snapshot(), ([{"sku": str(i)} for i in range(200)], []))
        self.assertEqual(
            self.calls,
            [
                ("/v1/inventory?limit=200&offset=0", "Bearer example"),
                ("/v1/inventory?limit=200&offset=200", "Bearer example"),
                ("/v1/reservations?limit=200&offset=0", "Bearer example"),
            ],
        )

    def test_error_message(self):
        with self.assertRaisesRegex(ClientError, "No stock"):
            self.client.reserve(order_lines("WEB-108", {"MIC-01": "3"}))

    def test_no_redirects(self):
        with self.assertRaises(ClientError):
            self.client.finish("WEB-108", "cancel")
        self.assertEqual(self.calls, [("/v1/reservations/WEB-108/cancel", "Bearer example")])
