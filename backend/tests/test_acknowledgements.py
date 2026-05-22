"""Phase 1 / Block 2 — POST /api/v1/acknowledgements tests.

Spec refs:
- BRD §4.3
- Architecture §5.2, §6 (acknowledgements table), §8 (API-key auth)
- PHASE_1_TASKS Block 2.2
"""

from __future__ import annotations


VALID_PAYLOAD = {
    "line_user_id": "U_test_user_1234567890abcdef",
    "button_id": "ack_promo_2026_05",
    "context": {"campaign": "may", "variant": "A"},
    "client_timestamp": "2026-05-22T10:15:00+07:00",
}


def test_missing_api_key_returns_401(client):
    r = client.post("/api/v1/acknowledgements", json=VALID_PAYLOAD)
    assert r.status_code == 401


def test_bad_api_key_returns_401(client):
    r = client.post(
        "/api/v1/acknowledgements",
        json=VALID_PAYLOAD,
        headers={"X-API-Key": "not-a-real-key"},
    )
    assert r.status_code == 401


def test_inactive_api_key_returns_401(client, inactive_api_key):
    r = client.post(
        "/api/v1/acknowledgements",
        json=VALID_PAYLOAD,
        headers={"X-API-Key": inactive_api_key},
    )
    assert r.status_code == 401


def test_valid_request_returns_201_with_ack_id(client, seeded_api_key, db_session):
    raw, key_row = seeded_api_key
    r = client.post(
        "/api/v1/acknowledgements",
        json=VALID_PAYLOAD,
        headers={"X-API-Key": raw},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert "ack_id" in body
    assert isinstance(body["ack_id"], int)

    # Confirm the row landed in the DB with the right fields
    from app.db.models import Acknowledgement

    row = db_session.query(Acknowledgement).filter_by(id=body["ack_id"]).one()
    assert row.line_user_id == VALID_PAYLOAD["line_user_id"]
    assert row.button_id == VALID_PAYLOAD["button_id"]
    assert row.api_key_id == key_row.id
    assert row.context_json is not None
    assert row.client_timestamp is not None
    assert row.server_timestamp is not None


def test_missing_required_field_returns_422(client, seeded_api_key):
    raw, _ = seeded_api_key
    bad = dict(VALID_PAYLOAD)
    del bad["line_user_id"]
    r = client.post("/api/v1/acknowledgements", json=bad, headers={"X-API-Key": raw})
    assert r.status_code == 422


def test_idempotent_duplicate_returns_same_ack_id(client, seeded_api_key):
    """Same (line_user_id, button_id, client_timestamp) replayed → same id."""
    raw, _ = seeded_api_key
    payload = dict(VALID_PAYLOAD)
    payload["line_user_id"] = "U_idem_test_user"
    payload["button_id"] = "ack_idem_test"
    payload["client_timestamp"] = "2026-05-22T11:00:00+07:00"

    first = client.post("/api/v1/acknowledgements", json=payload, headers={"X-API-Key": raw})
    assert first.status_code == 201, first.text
    first_id = first.json()["ack_id"]

    second = client.post("/api/v1/acknowledgements", json=payload, headers={"X-API-Key": raw})
    assert second.status_code in (200, 201), second.text
    assert second.json()["ack_id"] == first_id


def test_button_id_optional(client, seeded_api_key):
    """`button_id` is nullable; ack without it should still 201."""
    raw, _ = seeded_api_key
    payload = {
        "line_user_id": "U_no_button_id_user",
        "client_timestamp": "2026-05-22T12:00:00+07:00",
    }
    r = client.post("/api/v1/acknowledgements", json=payload, headers={"X-API-Key": raw})
    assert r.status_code == 201, r.text


def test_context_optional(client, seeded_api_key):
    """`context` is nullable."""
    raw, _ = seeded_api_key
    payload = {
        "line_user_id": "U_no_context_user",
        "button_id": "ack_no_ctx",
        "client_timestamp": "2026-05-22T13:00:00+07:00",
    }
    r = client.post("/api/v1/acknowledgements", json=payload, headers={"X-API-Key": raw})
    assert r.status_code == 201, r.text
