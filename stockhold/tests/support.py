"""Tests share a PostgreSQL instance but never a schema or business records."""

import os
import secrets
import unittest
from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from stockhold.api import create_app
from stockhold.database import connect, migrate


@contextmanager
def isolated_dsn(*, migrate_now=True):
    root = os.environ["STOCKHOLD_TEST_DSN"]
    schema = "test_" + uuid4().hex
    with connect(root) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        dsn = make_conninfo(root, options=f"-csearch_path={schema}")
        if migrate_now:
            migrate(dsn)
        yield dsn
    finally:
        with connect(root) as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


class ApiCase(unittest.TestCase):
    def setUp(self):
        self.dsn = self.enterContext(isolated_dsn())
        self.operator = secrets.token_urlsafe(32)
        self.viewer = secrets.token_urlsafe(32)
        self.client = self.new_client()
        self.addCleanup(self.client.close)

    def new_client(self):
        app = create_app(self.dsn, self.operator, self.viewer)
        return TestClient(app, headers={"Authorization": f"Bearer {self.operator}"})

    def add_item(self, sku, on_hand):
        response = self.client.post(
            "/v1/receipts",
            json={
                "receipt_id": f"IN-{sku}",
                "sku": sku,
                "name": sku,
                "quantity": on_hand,
            },
        )
        self.assertEqual(response.status_code, 201, response.text)

    def inventory(self, sku):
        response = self.client.get(f"/v1/inventory/{sku}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()
