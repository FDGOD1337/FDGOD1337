"""Regression tests against real PostgreSQL transactions in independent schemas."""

from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient

from stockhold import database, reports, service
from stockhold.api import create_app
from stockhold.database import connect, migrate
from stockhold.expiry import expire_one
from stockhold.models import Order
from tests.support import isolated_dsn


@pytest.fixture
def dsn():
    with isolated_dsn() as name:
        yield name


@pytest.fixture
def client(dsn):
    key = token_urlsafe(32)
    app = create_app(dsn, key, token_urlsafe(32))
    with TestClient(app, headers={"Authorization": "Bearer " + key}) as api:
        supply(api, "IN-1", 5)
        yield api


def supply(api, receipt_id, quantity):
    receipt = {"receipt_id": receipt_id, "sku": "MIC", "name": "Микрофон", "quantity": quantity}
    assert api.post("/v1/receipts", json=receipt).status_code == 201


def order(number="WEB-1", quantity=1, **params):
    return {"order_id": number, "lines": [{"sku": "MIC", "quantity": quantity}], **params}


def backdate(dsn):
    # Advance the scenario without sleeping or relying on the CI machine's clock.
    with connect(dsn) as db:
        db.execute(
            """UPDATE reservations SET expires_at = statement_timestamp() - interval '1 second'
               WHERE ttl_seconds IS NOT NULL"""
        )


def test_dashboard_during_concurrent_reservation(client, dsn, monkeypatch):
    def reserve_between_reads(db, limit, offset):
        current = original(db, limit, offset)
        with connect(dsn) as other:
            service.reserve(other, Order(**order(quantity=5)))
        return current

    original = service.inventory
    with monkeypatch.context() as patch:
        patch.setattr(service, "inventory", reserve_between_reads)
        before = client.get("/v1/dashboard").json()

    assert before["inventory"][0]["available"] == 5
    assert before["orders"] == []
    after = client.get("/v1/dashboard").json()
    assert after["inventory"][0]["available"] == 0
    assert after["orders"][0]["order_id"] == "WEB-1"


def test_large_dashboard_never_returns_partial_totals(client, monkeypatch):
    monkeypatch.setattr(reports, "DASHBOARD_LIMIT", 1)
    for number in ("WEB-1", "WEB-2"):
        assert client.post("/v1/reservations", json=order(number)).status_code == 201
    response = client.get("/v1/dashboard")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "dashboard_limit"
    assert len(client.get("/v1/reservations").json()["items"]) == 2


def test_audit_rebuilds_balance_from_documents(client, dsn):
    supply(client, "IN-2", 4)
    for name, qty in [("SHIP", 3), ("CANCEL", 2), ("HOLD", 4)]:
        assert client.post("/v1/reservations", json=order(name, qty)).status_code == 201
    assert client.post("/v1/reservations/SHIP/ship").status_code == 200
    assert client.post("/v1/reservations/CANCEL/cancel").status_code == 200
    assert client.get("/v1/audit").json() == {"items": []}
    # A bad manual adjustment can satisfy row constraints but contradict the ledger.
    with connect(dsn) as db:
        db.execute("UPDATE inventory SET on_hand=7, reserved=3 WHERE sku='MIC'")
    mismatch = {
        "sku": "MIC",
        "on_hand": 7,
        "reserved": 3,
        "expected_on_hand": 6,
        "expected_reserved": 4,
    }
    assert client.get("/v1/audit").json()["items"] == [mismatch]
    assert client.get("/v1/inventory/MIC").json()["reserved"] == 3


def test_retry_does_not_extend_a_deadline(client, dsn):
    payload = order(ttl_seconds=3600)
    first = client.post("/v1/reservations", json=payload)
    assert first.status_code == 201 and first.json()["expires_at"]
    repeat = client.post("/v1/reservations", json=payload)
    assert repeat.status_code == 200 and repeat.json() == first.json()
    for change in [order(), order(ttl_seconds=1800)]:
        assert client.post("/v1/reservations", json=change).status_code == 409
    with connect(dsn) as db:
        assert expire_one(db) is None
    assert client.post("/v1/reservations/WEB-1/ship").status_code == 200
    backdate(dsn)
    with connect(dsn) as db:
        assert expire_one(db) is None
    assert client.get("/v1/inventory/MIC").json()["on_hand"] == 4


def test_invalid_lifetimes_are_refused_before_booking(client):
    for value in [0, -1, 86401, 1.2, True, "300"]:
        assert client.post("/v1/reservations", json=order(ttl_seconds=value)).status_code == 422
    assert client.get("/v1/inventory/MIC").json()["available"] == 5


def test_expired_order_cannot_ship_even_if_worker_was_offline(client, dsn):
    payload = order(quantity=5, ttl_seconds=60)
    assert client.post("/v1/reservations", json=payload).status_code == 201
    backdate(dsn)
    for action in ("ship", "cancel"):
        result = client.post(f"/v1/reservations/WEB-1/{action}")
        assert result.status_code == 409 and result.json()["detail"]["code"] == "expired"
    with connect(dsn) as db:
        assert expire_one(db) == "WEB-1"
        assert expire_one(db) is None
    replay = client.post("/v1/reservations", json=payload)
    assert replay.status_code == 200 and replay.json()["status"] == "expired"
    events = client.get("/v1/reservations/WEB-1/events").json()["items"]
    assert [e["kind"] for e in events] == ["reserved", "expired"]
    assert client.get("/v1/inventory/MIC").json()["available"] == 5
    assert client.get("/v1/audit").json()["items"] == []
    assert client.post("/v1/reservations", json=order("WEB-2", 5)).status_code == 201


def test_worker_skips_locked_order_and_leaves_permanent_holds(client, dsn):
    for number in ("A", "B"):
        assert (
            client.post("/v1/reservations", json=order(number, ttl_seconds=60)).status_code == 201
        )
    assert client.post("/v1/reservations", json=order("C")).status_code == 201
    backdate(dsn)
    with connect(dsn) as other:
        other.execute("SELECT order_id FROM reservations WHERE order_id='A' FOR UPDATE")
        with connect(dsn) as db:
            db.execute("SET LOCAL lock_timeout = '1s'")
            assert expire_one(db) == "B"
            assert expire_one(db) is None
    with connect(dsn) as db:
        assert expire_one(db) == "A"
        assert expire_one(db) is None
    assert client.get("/v1/inventory/MIC").json()["reserved"] == 1
    assert client.get("/v1/reservations/C").json()["expires_at"] is None


def test_upgrade_keeps_previously_booked_units(monkeypatch, tmp_path):
    first = next(database.SQL.glob("001_*.sql"))
    (tmp_path / first.name).write_bytes(first.read_bytes())
    with isolated_dsn(migrate_now=False) as name:
        with monkeypatch.context() as patch:
            patch.setattr(database, "SQL", tmp_path)
            migrate(name)
        with connect(name) as db:
            db.execute("INSERT INTO inventory(sku,name,on_hand,reserved) VALUES ('MIC','Mic',1,1)")
            db.execute("INSERT INTO receipts VALUES ('IN','MIC',1)")
            db.execute("INSERT INTO reservations(order_id) VALUES ('OLD')")
            db.execute("INSERT INTO reservation_lines VALUES ('OLD','MIC',1)")
            service.record(db, "OLD", "reserved")
        migrate(name)
        migrate(name)
        with connect(name) as db:
            assert expire_one(db) is None
            assert service.get_order(db, "OLD")["ttl_seconds"] is None
            assert service.finish(db, "OLD", "shipped")["status"] == "shipped"
            assert reports.discrepancies(db, 100, 0) == []


def test_documented_conflict_matches_live_http_response(client):
    spec = client.get("/openapi.json").json()
    responses = spec["paths"]["/v1/reservations"]["post"]["responses"]
    assert {"200", "201", "401", "403", "404", "409", "422", "503"} <= responses.keys()
    example = responses["409"]["content"]["application/json"]["example"]
    rejected = client.post("/v1/reservations", json=order(quantity=6))
    assert rejected.status_code == 409
    assert rejected.json()["detail"]["code"] == example["detail"]["code"]
