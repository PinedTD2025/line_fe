"""Phase 1.5 / Block 6.3 — POST /api/v1/acknowledgements/liff tests.

Spec refs: BRD §4.3.b, Architecture §5.2.b, PHASE_1_TASKS Block 6.
"""

from __future__ import annotations


VALID_BODY = {
    "button_id": "ack_promo_2026_05",
    "context": {
        "store_id": "ST001",
        "chat_type": "group",
        "chat_id": "Cgroup_abc",
    },
    "client_timestamp": "2026-05-22T15:00:00+07:00",
}


def test_missing_auth_returns_401(client):
    r = client.post("/api/v1/acknowledgements/liff", json=VALID_BODY)
    assert r.status_code == 401


def test_dev_user_id_accepted_in_dev_mode(client, db_session):
    """In APP_ENV=dev the stub accepts ?devUserId=… in place of a real token."""
    r = client.post(
        "/api/v1/acknowledgements/liff?devUserId=U_liff_test_1",
        json=VALID_BODY,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert "ack_id" in body

    from app.db.models import Acknowledgement

    row = db_session.query(Acknowledgement).filter_by(id=body["ack_id"]).one()
    assert row.line_user_id == "U_liff_test_1"
    assert row.button_id == "ack_promo_2026_05"
    assert row.api_key_id is None  # LIFF path stores no api_key_id
    assert row.context_json is not None
    assert "store_id" in row.context_json
    assert "chat_id" in row.context_json


def test_x_dev_user_id_header_also_accepted(client):
    """Header form is supported too (the LIFF page sends Bearer auth in prod)."""
    body = dict(VALID_BODY)
    body["button_id"] = "ack_header_form"
    body["client_timestamp"] = "2026-05-22T15:01:00+07:00"
    r = client.post(
        "/api/v1/acknowledgements/liff",
        json=body,
        headers={"X-Dev-User-Id": "U_header_user"},
    )
    assert r.status_code == 201, r.text


def test_idempotent_replay_returns_same_id(client):
    body = dict(VALID_BODY)
    body["button_id"] = "ack_liff_idem"
    body["client_timestamp"] = "2026-05-22T15:30:00+07:00"
    body["context"] = {"store_id": "ST002"}

    first = client.post(
        "/api/v1/acknowledgements/liff?devUserId=U_liff_idem",
        json=body,
    )
    assert first.status_code == 201, first.text
    first_id = first.json()["ack_id"]

    second = client.post(
        "/api/v1/acknowledgements/liff?devUserId=U_liff_idem",
        json=body,
    )
    assert second.status_code in (200, 201), second.text
    assert second.json()["ack_id"] == first_id


def test_missing_required_field_returns_422(client):
    bad = dict(VALID_BODY)
    del bad["client_timestamp"]
    r = client.post(
        "/api/v1/acknowledgements/liff?devUserId=U_validation_test",
        json=bad,
    )
    assert r.status_code == 422


def test_context_and_button_id_both_optional(client):
    """Minimal valid LIFF ack body."""
    minimal = {"client_timestamp": "2026-05-22T16:00:00+07:00"}
    r = client.post(
        "/api/v1/acknowledgements/liff?devUserId=U_minimal_liff",
        json=minimal,
    )
    assert r.status_code == 201, r.text
