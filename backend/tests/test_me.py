"""Phase 2 / Block 3.2 — GET /api/v1/me tests.

Spec refs: Architecture §5.1, BRD §3, PHASE_2_TASKS Block 3.2.
"""

from __future__ import annotations

import pytest


@pytest.fixture
def stores_seeded(db_session):
    from app.db.models import Store, UserStoreMap

    s001 = Store(code="ST001", name="Pilot Store 1", active=True)
    s002 = Store(code="ST002", name="Pilot Store 2", active=True)
    db_session.add_all([s001, s002])
    db_session.commit()
    db_session.refresh(s001)
    db_session.refresh(s002)

    db_session.add(UserStoreMap(line_user_id="U_phase2_mapped", store_id=s002.id))
    db_session.commit()

    yield {"s001": s001, "s002": s002}

    db_session.query(UserStoreMap).delete()
    db_session.query(Store).delete()
    db_session.commit()


def test_missing_auth_returns_401(client):
    r = client.get("/api/v1/me")
    assert r.status_code == 401


def test_devUserId_with_mapped_user_returns_context(client, stores_seeded):
    r = client.get("/api/v1/me?devUserId=U_phase2_mapped")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["line_user_id"] == "U_phase2_mapped"
    assert body["store"]["code"] == "ST002"
    assert body["store"]["name"] == "Pilot Store 2"
    assert body["shift"] in ("morning", "afternoon")
    assert isinstance(body["submission_date"], str)
    # ISO date, 10 chars
    assert len(body["submission_date"]) == 10


def test_storeId_param_overrides_mapping(client, stores_seeded):
    r = client.get("/api/v1/me?devUserId=U_phase2_mapped&storeId=ST001")
    assert r.status_code == 200, r.text
    assert r.json()["store"]["code"] == "ST001"


def test_unknown_store_returns_409(client, stores_seeded):
    r = client.get("/api/v1/me?devUserId=U_phase2_mapped&storeId=ST_NOPE")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CONFLICT"


def test_unmapped_user_without_storeId_returns_409(client, stores_seeded):
    r = client.get("/api/v1/me?devUserId=U_phase2_unmapped")
    assert r.status_code == 409
