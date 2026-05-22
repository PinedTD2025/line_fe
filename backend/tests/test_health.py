"""Block 2.6 / 3.5 — /healthz + /readyz tests.

Spec refs:
- Architecture §5.3
- PHASE_0_TASKS Block 2.6, 3.5
"""

from __future__ import annotations


def test_healthz_returns_ok(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_readyz_returns_ok_when_db_and_storage_ready(client):
    r = client.get("/readyz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["checks"]["db"] == "ok"
    assert body["checks"]["storage"] == "ok"


def test_request_id_header_round_trip(client):
    r = client.get("/healthz", headers={"X-Request-ID": "test-rid-123"})
    assert r.headers.get("X-Request-ID") == "test-rid-123"


def test_request_id_generated_when_missing(client):
    r = client.get("/healthz")
    rid = r.headers.get("X-Request-ID")
    assert rid is not None and len(rid) > 0
