"""Run with python -m unittest discover -s desktop. No GUI or real key required."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

from sample import Practice, snapshot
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


class OfflineWarehouse(TestCase):
    def test_release_reserve_ship_and_reset(self):
        demo = Practice()
        original = demo.snapshot()
        demo.finish("WEB-108", "cancel")
        stock, orders = demo.snapshot()
        self.assertEqual(orders[0]["status"], "cancelled")
        self.assertEqual(stock[0]["available"], 1)
        key = demo.next_id()
        demo.reserve(order_lines(key, {"MIC-01": "1"}))
        stock, _ = demo.snapshot()
        self.assertEqual((stock[0]["on_hand"], stock[0]["reserved"]), (1, 1))
        demo.finish(key, "ship")
        stock, orders = demo.snapshot()
        self.assertEqual(orders[0]["status"], "shipped")
        self.assertEqual((stock[0]["on_hand"], stock[0]["reserved"]), (0, 0))
        with self.assertRaises(ClientError):
            demo.finish(key, "cancel")
        self.assertEqual(Practice().snapshot(), original)
        self.assertEqual(demo.snapshot(), (stock, orders))

    def test_shortage_or_duplicate_changes_nothing(self):
        demo = Practice()
        for order in (
            order_lines(demo.next_id(), {"ARM-02": "2", "MIC-01": "1"}),
            order_lines("WEB-108", {"ARM-02": "1"}),
        ):
            with self.subTest(order=order), self.assertRaises(ClientError):
                demo.reserve(order)
            self.assertEqual(demo.snapshot(), snapshot())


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
                stock, orders = snapshot()
                self.wfile.write(json.dumps({"inventory": stock, "orders": orders}).encode())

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

    def test_dashboard_is_a_single_authenticated_request(self):
        self.assertEqual(self.client.snapshot(), snapshot())
        self.assertEqual(self.calls, [("/v1/dashboard", "Bearer example")])

    def test_error_message(self):
        with self.assertRaisesRegex(ClientError, "No stock"):
            self.client.reserve(order_lines("WEB-108", {"MIC-01": "3"}))

    def test_no_redirects(self):
        with self.assertRaises(ClientError):
            self.client.finish("WEB-108", "cancel")
        self.assertEqual(self.calls, [("/v1/reservations/WEB-108/cancel", "Bearer example")])
