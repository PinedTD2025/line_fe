"""Phase 2 / Block 4.2 — POST /api/v1/comments tests.

Spec refs: BRD §4.2, Architecture §5.1 + §6 + §7.1 + §7.2, PHASE_2_TASKS Block 4.2.
"""

from __future__ import annotations

import pytest


@pytest.fixture
def comment_stores(db_session):
    from app.db.models import Store, UserStoreMap

    s = Store(code="ST_COMMENT_1", name="Comment Pilot", active=True)
    db_session.add(s)
    db_session.commit()
    db_session.refresh(s)
    db_session.add(UserStoreMap(line_user_id="U_comment_mapped", store_id=s.id))
    db_session.commit()
    yield s
    db_session.query(UserStoreMap).delete()
    db_session.query(Store).delete()
    db_session.commit()


def test_missing_auth_returns_401(client):
    r = client.post("/api/v1/comments", json={"body": "hello"})
    assert r.status_code == 401


def test_valid_request_creates_row(client, comment_stores, db_session):
    r = client.post(
        "/api/v1/comments?devUserId=U_comment_mapped",
        json={"body": "ระบบทำงานได้ดี — เครื่องชง coffee เสีย 1 เครื่อง"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert "comment_id" in body
    assert isinstance(body["comment_id"], int)

    from app.db.models import Comment

    row = db_session.query(Comment).filter_by(id=body["comment_id"]).one()
    assert row.line_user_id == "U_comment_mapped"
    assert row.store_id == comment_stores.id
    assert "coffee เสีย" in row.body
    assert row.shift in ("morning", "afternoon")
    assert row.shift_overridden is False
    assert row.submission_date is not None


def test_empty_body_returns_422(client, comment_stores):
    r = client.post(
        "/api/v1/comments?devUserId=U_comment_mapped",
        json={"body": ""},
    )
    assert r.status_code == 422


def test_body_too_long_returns_422(client, comment_stores):
    r = client.post(
        "/api/v1/comments?devUserId=U_comment_mapped",
        json={"body": "x" * 2001},
    )
    assert r.status_code == 422


def test_shift_override_morning(client, comment_stores, db_session):
    r = client.post(
        "/api/v1/comments?devUserId=U_comment_mapped",
        json={"body": "override test", "shift_override": "morning"},
    )
    assert r.status_code == 201, r.text
    cid = r.json()["comment_id"]
    from app.db.models import Comment

    row = db_session.query(Comment).filter_by(id=cid).one()
    assert row.shift == "morning"
    assert row.shift_overridden is True


def test_shift_override_afternoon(client, comment_stores, db_session):
    r = client.post(
        "/api/v1/comments?devUserId=U_comment_mapped",
        json={"body": "override pm", "shift_override": "afternoon"},
    )
    assert r.status_code == 201, r.text
    cid = r.json()["comment_id"]
    from app.db.models import Comment

    row = db_session.query(Comment).filter_by(id=cid).one()
    assert row.shift == "afternoon"
    assert row.shift_overridden is True


def test_invalid_shift_override_returns_422(client, comment_stores):
    r = client.post(
        "/api/v1/comments?devUserId=U_comment_mapped",
        json={"body": "x", "shift_override": "midnight"},
    )
    assert r.status_code == 422


def test_unresolved_store_returns_409(client, comment_stores):
    r = client.post(
        "/api/v1/comments?devUserId=U_unknown_for_comment",
        json={"body": "no store mapping"},
    )
    assert r.status_code == 409


def test_explicit_storeId_in_query_used(client, db_session):
    """Comment endpoint should honor `?storeId=` like /me does (same resolver)."""
    from app.db.models import Store

    s = Store(code="ST_DIRECT_1", name="Direct", active=True)
    db_session.add(s)
    db_session.commit()
    try:
        r = client.post(
            "/api/v1/comments?devUserId=U_unmapped_with_storeid&storeId=ST_DIRECT_1",
            json={"body": "explicit store"},
        )
        assert r.status_code == 201, r.text
    finally:
        from app.db.models import Comment

        db_session.query(Comment).filter_by(line_user_id="U_unmapped_with_storeid").delete()
        db_session.commit()
        db_session.delete(s)
        db_session.commit()
