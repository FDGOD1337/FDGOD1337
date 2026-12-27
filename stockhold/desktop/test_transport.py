"""Run with python -m unittest discover -s desktop. No GUI or real key required."""

import json
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

from sample import Practice, snapshot
from transport import Client, ClientError, order_lines
from widgets import ALL, STATUS, discrepancy_text, local_time, visible_orders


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

    def test_optional_deadline_in_seconds(self):
        items = {"ARM-02": "2"}
        self.assertNotIn("ttl_seconds", order_lines("TEST", items))
        for value in (60, 900, 1800, 3600):
            request = order_lines("TEST", items, ttl_seconds=value)
            self.assertEqual(request["ttl_seconds"], value)
        for value in (True, "60", 1.25, 0, -1, 86401):
            with self.subTest(value=value), self.assertRaises(ClientError):
                order_lines("TEST", items, ttl_seconds=value)

    def test_local_deadline_includes_date_and_seconds(self):
        source = "2026-01-02T01:15:30+05:00"
        expected = datetime.fromisoformat(source).astimezone().strftime("%d.%m.%Y в %H:%M:%S")
        self.assertEqual(local_time("2026-01-01T20:15:30Z"), expected)
        self.assertEqual(local_time(source), expected)
        self.assertEqual(local_time("2026-01-01T20:15:30"), "Время неизвестно")

    def test_filter_order_number_and_status_together(self):
        _, orders = snapshot()
        self.assertEqual(visible_orders(orders, "", ALL), orders)
        match = visible_orders(orders, "  web-10", STATUS["shipped"])
        self.assertEqual([o["order_id"] for o in match], ["WEB-106"])
        self.assertEqual(visible_orders(orders, "108", STATUS["shipped"]), [])
        self.assertEqual(visible_orders(orders, "108", ALL), [orders[0]])
        self.assertEqual(len(orders), 4)

    def test_audit_shows_signed_difference_and_keeps_sku(self):
        row = dict(sku="0017", on_hand=6, expected_on_hand=5, reserved=2, expected_reserved=4)
        self.assertEqual(
            discrepancy_text(row), "0017   ·   на складе +1 шт.   ·   в резерве -2 шт."
        )
        self.assertEqual(discrepancy_text(row | {"reserved": 4}), "0017   ·   на складе +1 шт.")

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
                if self.path.startswith("/v1/audit?"):
                    row = {
                        "sku": "MIC-01",
                        "on_hand": 2,
                        "expected_on_hand": 1,
                        "reserved": 0,
                        "expected_reserved": 1,
                    }
                    offset = int(self.path.rsplit("=", 1)[1])
                    self.wfile.write(json.dumps({"items": [row] if offset == 200 else []}).encode())
                    return
                stock, orders = snapshot()
                self.wfile.write(json.dumps({"inventory": stock, "orders": orders}).encode())

            def do_POST(self):
                calls.append((self.path, self.headers.get("Authorization")))
                if self.path == "/v1/reservations":
                    order = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    if order["order_id"] == "TIMED":
                        self.send_response(201)
                        self.end_headers()
                        self.wfile.write(json.dumps(order).encode())
                        return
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

    def test_audit_uses_authenticated_get_and_offset(self):
        self.assertEqual(self.client.audit_page(), [])
        (row,) = self.client.audit_page(200)
        self.assertEqual((row["sku"], row["on_hand"], row["expected_on_hand"]), ("MIC-01", 2, 1))
        self.assertEqual(
            self.calls,
            [
                ("/v1/audit?limit=200&offset=0", "Bearer example"),
                ("/v1/audit?limit=200&offset=200", "Bearer example"),
            ],
        )

    def test_incomplete_audit_is_never_a_clean_result(self):
        for response in ({}, None, {"items": None}, {"items": [{"sku": "MIC-01"}]}):
            with (
                self.subTest(response=response),
                patch.object(self.client, "_request", return_value=response),
                self.assertRaises(ClientError),
            ):
                self.client.audit_page()
        with self.assertRaises(ClientError):
            self.client.audit_page(-1)
        self.assertEqual(self.calls, [])

    def test_duration_arrives_at_the_server(self):
        order = order_lines("TIMED", {"MIC-01": "1"}, ttl_seconds=900)
        self.assertEqual(self.client.reserve(order), order)
        self.assertEqual(self.calls, [("/v1/reservations", "Bearer example")])

    def test_error_message(self):
        with self.assertRaisesRegex(ClientError, "No stock"):
            self.client.reserve(order_lines("WEB-108", {"MIC-01": "3"}))

    def test_no_redirects(self):
        with self.assertRaises(ClientError):
            self.client.finish("WEB-108", "cancel")
        self.assertEqual(self.calls, [("/v1/reservations/WEB-108/cancel", "Bearer example")])
