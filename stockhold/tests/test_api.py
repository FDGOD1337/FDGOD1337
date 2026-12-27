import unittest

import psycopg

from stockhold.api import create_app
from stockhold.database import connect, migrate
from tests.support import ApiCase


def cart(*lines):
    return {
        "order_id": "WEB-1",
        "lines": [{"sku": sku, "quantity": qty} for sku, qty in lines],
    }


class SettingsTests(unittest.TestCase):
    def test_refuse_unsafe_configuration(self):
        for keys in [("a" * 32, "a" * 32), ("", "b" * 32), ("x y" * 22, "a" * 32)]:
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                create_app("database", *keys)


class ApiTests(ApiCase):
    def test_health_and_schema(self):
        self.client.headers.clear()
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        schema = self.client.get("/openapi.json").json()
        self.assertIn("security", schema["paths"]["/v1/receipts"]["post"])

    def test_reject_unauthenticated_requests(self):
        self.client.headers.clear()
        for value in ["", "Basic fake", "Bearer unknown"]:
            response = self.client.get("/v1/inventory", headers={"Authorization": value})
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")

    def test_read_only_role(self):
        self.add_item("A", 2)
        self.client.headers["Authorization"] = "Bearer " + self.viewer
        self.assertEqual(self.inventory("A")["available"], 2)
        for route in [
            "receipts",
            "reservations",
            "reservations/X/ship",
            "reservations/X/cancel",
        ]:
            with self.subTest(route=route):
                response = self.client.post("/v1/" + route, json=cart(("A", 1)))
                self.assertEqual(response.status_code, 403)
        self.assertEqual(self.inventory("A")["available"], 2)

    def test_receipt_retry_and_conflicting_reuse(self):
        data = {"receipt_id": "R-1", "sku": "A", "name": "Кабель", "quantity": 5}
        first = self.client.post("/v1/receipts", json=data)
        retry = self.client.post("/v1/receipts", json=data)
        self.assertEqual((first.status_code, retry.status_code), (201, 200))
        self.assertEqual(retry.json(), first.json())
        for change in [
            {"sku": "B"},
            {"quantity": 7},
            {"receipt_id": "R-2", "name": "Другое"},
        ]:
            response = self.client.post("/v1/receipts", json=data | change)
            self.assertEqual(response.status_code, 409)
        self.assertEqual(self.inventory("A")["available"], 5)
        self.assertEqual(self.client.get("/v1/inventory/B").status_code, 404)
        self.client.post("/v1/receipts", json=data | {"receipt_id": "R-2"})
        self.assertEqual(self.inventory("A")["on_hand"], 10)

    def test_validate_before_mutating(self):
        self.add_item("A", 5)
        for data in [
            cart(),
            cart(("A", 0)),
            cart(("A", -1)),
            cart(("A", True)),
            cart(("A", "2")),
            cart(("A", 1.5)),
            cart(("A", 600000), ("A", 500000)),
            cart(("a", 1)),
            cart(("A", 1)) | {"status": "shipped"},
            cart(*[("A", 1)] * 101),
        ]:
            with self.subTest(data=data):
                self.assertEqual(self.client.post("/v1/reservations", json=data).status_code, 422)
        self.assertEqual(self.inventory("A")["reserved"], 0)

    def test_missing_or_insufficient_item_rolls_back_whole_order(self):
        self.add_item("A", 4)
        self.add_item("B", 1)
        for sku, status in [("B", 409), ("C", 404)]:
            request = cart(("A", 2), (sku, 2))
            self.assertEqual(self.client.post("/v1/reservations", json=request).status_code, status)
            self.assertEqual(self.inventory("A")["available"], 4)
            self.assertEqual(self.client.get("/v1/reservations/WEB-1/events").status_code, 404)
        valid = self.client.post("/v1/reservations", json=cart(("A", 3)))
        self.assertEqual(valid.status_code, 201)

    def test_single_units_and_two_packs_share_the_same_stock(self):
        # Example from medusajs/medusa #17032, quantities expressed in base units.
        self.add_item("CABLE", 10)
        first = cart(("CABLE", 5))
        second = cart(("CABLE", 3), ("CABLE", 2 * 2)) | {"order_id": "WEB-2"}
        self.assertEqual(self.client.post("/v1/reservations", json=first).status_code, 201)
        refused = self.client.post("/v1/reservations", json=second)
        self.assertEqual(refused.status_code, 409)
        self.assertEqual(refused.json()["detail"]["code"], "insufficient_stock")
        self.assertEqual(self.inventory("CABLE")["available"], 5)
        self.assertEqual(self.client.get("/v1/reservations/WEB-2").status_code, 404)
        self.client.post("/v1/reservations/WEB-1/cancel")
        accepted = self.client.post("/v1/reservations", json=second)
        self.assertEqual(accepted.status_code, 201)
        self.assertEqual(accepted.json()["lines"], [{"sku": "CABLE", "quantity": 7}])
        self.assertEqual(self.inventory("CABLE")["available"], 3)

    def test_reordered_retry_uses_canonical_totals(self):
        self.add_item("A", 3)
        self.add_item("B", 2)
        request = cart(("A", 1), ("B", 2), ("A", 2))
        first = self.client.post("/v1/reservations", json=request)
        retry = self.client.post("/v1/reservations", json=cart(("B", 2), ("A", 3)))
        self.assertEqual(first.headers["Location"], "/v1/reservations/WEB-1")
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(retry.json(), first.json())
        self.assertEqual(self.inventory("A")["reserved"], 3)

    def check_close(self, action, other, status, remaining):
        self.add_item("A", 5)
        order = cart(("A", 2))
        self.client.post("/v1/reservations", json=order)
        self.assertEqual(self.inventory("A")["available"], 3)
        path = "/v1/reservations/WEB-1/"
        first = self.client.post(path + action)
        self.assertEqual(first.json()["status"], status)
        self.assertEqual(self.client.post(path + action).json(), first.json())
        self.assertEqual(self.client.post(path + other).status_code, 409)
        self.assertEqual(self.client.post("/v1/reservations", json=order).json(), first.json())
        item = self.inventory("A")
        self.assertEqual(
            (item["on_hand"], item["available"], item["reserved"]),
            (remaining, remaining, 0),
        )
        events = self.client.get(path + "events").json()["items"]
        self.assertEqual([e["kind"] for e in events], ["reserved", status])

    def test_ship_once(self):
        self.check_close("ship", "cancel", "shipped", 3)

    def test_cancel_once(self):
        self.check_close("cancel", "ship", "cancelled", 5)

    def test_filter_and_pagination(self):
        for sku in ["A", "B", "C"]:
            self.add_item(sku, 1)
            self.client.post("/v1/reservations", json=cart((sku, 1)) | {"order_id": sku})
        self.client.post("/v1/reservations/B/ship")
        response = self.client.get("/v1/reservations?status=shipped").json()
        self.assertEqual([row["order_id"] for row in response["items"]], ["B"])
        page = self.client.get("/v1/inventory?offset=1&limit=1").json()
        self.assertEqual([row["sku"] for row in page["items"]], ["B"])
        self.assertEqual(self.client.get("/v1/reservations?limit=201").status_code, 422)

    def test_schema_reapply_preserves_data_and_checks(self):
        self.add_item("A", 2)
        migrate(self.dsn)
        with self.assertRaises(psycopg.errors.CheckViolation), connect(self.dsn) as db:
            db.execute("UPDATE inventory SET reserved = 3 WHERE sku = 'A'")
        self.assertEqual(self.inventory("A")["available"], 2)

    def test_database_error_rolls_back_stock_and_order(self):
        self.add_item("A", 2)
        with connect(self.dsn) as db:
            db.execute("ALTER TABLE order_events ADD CONSTRAINT simulate_failure CHECK(false)")
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.client.post("/v1/reservations", json=cart(("A", 2)))
        self.assertEqual(self.inventory("A")["reserved"], 0)
        self.assertEqual(self.client.get("/v1/reservations/WEB-1").status_code, 404)
