"""Exercise independent API instances sharing one PostgreSQL database."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from threading import Barrier

from tests.support import ApiCase

RESERVATIONS = "/v1/reservations"


def order(order_id, *lines):
    return {
        "order_id": order_id,
        "lines": [{"sku": sku, "quantity": quantity} for sku, quantity in lines],
    }


class ConcurrencyTests(ApiCase):
    def race(self, *requests):
        ready = Barrier(len(requests), timeout=10)

        def post(client, request):
            path, body = request
            ready.wait()
            return client.post(path, json=body)

        # Construct each independent app before the race, then run HTTP requests concurrently.
        with ExitStack() as clients, ThreadPoolExecutor(max_workers=len(requests)) as pool:
            sessions = [clients.enter_context(self.new_client()) for _ in requests]
            # Resolve FastAPI's lazy routing and establish the connections before the barrier.
            for session in sessions:
                self.assertEqual(session.get("/v1/inventory").status_code, 200)
            return list(pool.map(post, sessions, requests))

    def reserve_once(self, *orders, other_status=409):
        responses = self.race(*[(RESERVATIONS, body) for body in orders])
        codes = [response.status_code for response in responses]
        self.assertCountEqual(codes, [201] + [other_status] * (len(orders) - 1))
        return orders[codes.index(201)]

    def assert_stock(self, sku, on_hand, reserved):
        item = self.inventory(sku)
        self.assertEqual(item["on_hand"], on_hand)
        self.assertEqual(item["reserved"], reserved)
        self.assertEqual(item["available"], on_hand - reserved)

    def assert_events(self, order_id, *expected):
        response = self.client.get(f"{RESERVATIONS}/{order_id}/events")
        self.assertEqual(response.status_code, 200)
        self.assertCountEqual([e["kind"] for e in response.json()["items"]], expected)

    def test_only_one_of_eight_orders_gets_the_last_item(self):
        self.add_item("MIC-01", 1)
        orders = [order(f"WEB-{i}", ("MIC-01", 1)) for i in range(8)]
        winner = self.reserve_once(*orders)
        self.assert_stock("MIC-01", on_hand=1, reserved=1)
        self.assert_events(winner["order_id"], "reserved")

    def test_retries_record_one_reservation_and_one_event(self):
        self.add_item("MIC-01", 8)
        body = order("WEB-1", ("MIC-01", 2))
        self.reserve_once(body, body, body, body, other_status=200)
        self.assert_stock("MIC-01", on_hand=8, reserved=2)
        self.assert_events("WEB-1", "reserved")

    def test_conflicting_reuse_of_order_id_preserves_winning_payload(self):
        self.add_item("MIC-01", 10)
        winner = self.reserve_once(
            order("WEB-1", ("MIC-01", 2)),
            order("WEB-1", ("MIC-01", 5)),
        )
        stored = self.client.get(f"{RESERVATIONS}/WEB-1").json()
        self.assertEqual(stored["lines"], winner["lines"])
        self.assert_stock("MIC-01", on_hand=10, reserved=winner["lines"][0]["quantity"])
        self.assert_events("WEB-1", "reserved")

    def test_repeated_sku_is_checked_as_a_total(self):
        # After the first order, each line fits individually but their sum does not.
        self.add_item("MIC-01", 6)
        lines = (("MIC-01", 2), ("MIC-01", 2))
        self.reserve_once(order("WEB-1", *lines), order("WEB-2", *lines))
        self.assert_stock("MIC-01", on_hand=6, reserved=4)

    def test_opposite_line_orders_never_leave_a_partial_reservation(self):
        self.add_item("CABLE", 5)
        self.add_item("MIC-01", 1)
        orders = [
            order("WEB-1", ("CABLE", 2), ("MIC-01", 1)),
            order("WEB-2", ("MIC-01", 1), ("CABLE", 3)),
        ]
        winner = self.reserve_once(*orders)
        loser = next(o for o in orders if o != winner)
        missing = self.client.get(f"{RESERVATIONS}/{loser['order_id']}")
        self.assertEqual(missing.status_code, 404)
        self.assert_stock("MIC-01", on_hand=1, reserved=1)
        cables = 2 if winner["order_id"] == "WEB-1" else 3
        self.assert_stock("CABLE", on_hand=5, reserved=cables)

    def test_ship_and_cancel_are_mutually_exclusive(self):
        self.add_item("MIC-01", 3)
        body = order("WEB-1", ("MIC-01", 2))
        self.assertEqual(self.client.post(RESERVATIONS, json=body).status_code, 201)
        path = f"{RESERVATIONS}/WEB-1"
        ship, cancel = self.race((f"{path}/ship", None), (f"{path}/cancel", None))
        self.assertCountEqual([ship.status_code, cancel.status_code], [200, 409])
        shipped = ship.status_code == 200
        status = "shipped" if shipped else "cancelled"
        self.assertEqual(self.client.get(path).json()["status"], status)
        self.assert_stock("MIC-01", on_hand=1 if shipped else 3, reserved=0)
        self.assert_events("WEB-1", "reserved", status)
