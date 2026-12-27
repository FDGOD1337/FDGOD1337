"""Exercise bounded PostgreSQL connections across independent HTTP transactions."""

import secrets

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from stockhold import api, database
from tests.support import isolated_dsn


@pytest.fixture
def client(monkeypatch):
    # With a single slot, reuse and a full pool are deterministic.
    def single_slot(dsn):
        return ConnectionPool(
            dsn,
            kwargs=database.OPTIONS,
            open=False,
            min_size=0,
            max_size=1,
            timeout=1,
            check=ConnectionPool.check_connection,
        )

    monkeypatch.setattr(api, "api_pool", single_slot)
    with isolated_dsn() as dsn:
        key = secrets.token_hex()
        app = api.create_app(dsn, key, secrets.token_hex())
        with TestClient(app, headers={"Authorization": "Bearer " + key}) as session:
            yield session
        assert app.state.pool.closed


def test_read_only_snapshot_does_not_change_the_next_transaction(client):
    pool = client.app.state.pool
    assert client.get("/v1/dashboard").status_code == 200
    data = {"receipt_id": "IN-1", "sku": "A", "quantity": 3, "name": "Кабель"}
    assert client.post("/v1/receipts", json=data).status_code == 201
    assert client.get("/v1/inventory/A").json()["available"] == 3
    assert pool.get_stats()["connections_num"] == 1


def test_failure_rolls_back_before_the_next_client_receives_the_connection(client):
    data = {"order_id": "CART-1", "lines": [{"sku": "UNKNOWN", "quantity": 2}]}
    assert client.post("/v1/reservations", json=data).status_code == 404
    assert client.get("/v1/reservations/CART-1").status_code == 404
    assert client.get("/v1/dashboard").json() == {"inventory": [], "orders": []}
    assert client.app.state.pool.get_stats()["connections_num"] == 1


def test_saturation_returns_retry_hint_and_recovers(client):
    pool = client.app.state.pool
    with pool.connection():
        result = client.get("/v1/inventory")
        assert result.status_code == 503
        assert result.headers["Retry-After"] == "3"
        assert result.json()["detail"]["code"] == "unavailable"
    assert client.get("/v1/inventory").status_code == 200


def test_closed_session_is_replaced(client):
    pool = client.app.state.pool
    with pool.connection() as db:
        db.close()
    assert client.get("/health").json() == {"status": "ok"}
    assert pool.get_stats()["connections_num"] == 2
