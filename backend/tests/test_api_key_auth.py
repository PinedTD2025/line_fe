"""Block 4.5 — API key auth dependency tests.

Spec refs:
- Architecture §5.2, §8
- PHASE_0_TASKS Block 4.5
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient


@pytest.fixture
def protected_client():
    """A throwaway FastAPI app with a single API-key-gated route, sharing the test DB."""
    from app.core.security import require_api_key
    from app.db.models import ApiKey

    app = FastAPI()

    @app.get("/protected")
    def protected(key: ApiKey = Depends(require_api_key)):
        return {"ok": True, "key_id": key.id}

    return TestClient(app)


def test_missing_api_key_header_returns_401(protected_client):
    r = protected_client.get("/protected")
    assert r.status_code == 401


def test_bad_api_key_returns_401(protected_client):
    r = protected_client.get("/protected", headers={"X-API-Key": "not-a-real-key"})
    assert r.status_code == 401


def test_inactive_api_key_returns_401(protected_client, inactive_api_key):
    r = protected_client.get("/protected", headers={"X-API-Key": inactive_api_key})
    assert r.status_code == 401


def test_valid_active_api_key_returns_200(protected_client, seeded_api_key):
    raw, row = seeded_api_key
    r = protected_client.get("/protected", headers={"X-API-Key": raw})
    assert r.status_code == 200
    assert r.json() == {"ok": True, "key_id": row.id}
