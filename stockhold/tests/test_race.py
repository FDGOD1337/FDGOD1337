"""Test the CLI against the API with a controlled interruption after a real commit."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import race
from tests.support import ApiCase


class RaceTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.add_item("MIC-01", 1)
        self.enterContext(patch.dict(os.environ, {race.TOKEN: self.operator}))
        self.enterContext(patch("race.request", side_effect=self.request))
        api = self.enterContext(patch("race.Client")).return_value
        api.snapshot.side_effect = lambda: ([], self.client.get("/v1/reservations").json()["items"])
        api.finish.side_effect = lambda order_id, action: self.client.post(
            f"/v1/reservations/{order_id}/{action}"
        )
        self.lose_reply = False

    def request(self, key, path, body=None):
        with self.new_client() as client:
            response = (
                client.post("/v1" + path, json=body)
                if body is not None
                else client.get("/v1" + path)
            )
        if self.lose_reply and response.status_code == 201:
            raise TimeoutError("Reply lost after commit")
        return response.status_code, response.json()

    def test_lost_reply_releases_only_the_test_order(self):
        self.add_item("CABLE", 1)
        unrelated = {"order_id": "WEB-1", "lines": [{"sku": "CABLE", "quantity": 1}]}
        self.assertEqual(self.client.post("/v1/reservations", json=unrelated).status_code, 201)
        self.lose_reply = True
        with self.assertRaisesRegex(TimeoutError, "Reply lost"):
            race.run(self.operator)
        self.assertEqual(self.inventory("MIC-01")["available"], 1)
        self.assertEqual(self.inventory("CABLE")["reserved"], 1)

    def test_saved_order_can_be_verified_without_writes(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "winner.txt"
            with patch.object(sys, "argv", ["race.py", "--save-winner", str(path)]):
                race.main()
            self.assertRegex(path.read_text().strip(), r"^TEST-[A-F0-9]{24}-[0-7]$")
            before = self.client.get("/v1/reservations").json()
            with patch.object(sys, "argv", ["race.py", "--verify-winner", str(path)]):
                race.main()
            self.assertEqual(self.client.get("/v1/reservations").json(), before)

    def test_missing_order_fails_verification(self):
        with self.assertRaisesRegex(RuntimeError, "Expected the cancelled"):
            race.verify(self.operator, "TEST-" + "A" * 24 + "-0")
