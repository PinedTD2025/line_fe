"""Phase 2 / Block 2.3 — store resolver tests.

Spec refs: Architecture §7.2, BRD §3.

Priority order:
1. Explicit `storeId` param (validated to exist + active) wins.
2. Else fall back to `user_store_map` lookup.
3. Else raise `StoreNotResolved` (→ 409 STORE_NOT_RESOLVED).
"""

from __future__ import annotations

import pytest


@pytest.fixture
def seeded_stores_and_mapping(db_session):
    """Two stores + a mapping for one test user."""
    from app.db.models import Store, UserStoreMap

    active = Store(code="ST001", name="Pilot 1", active=True)
    other = Store(code="ST002", name="Pilot 2", active=True)
    inactive = Store(code="ST999", name="Closed", active=False)
    db_session.add_all([active, other, inactive])
    db_session.commit()
    db_session.refresh(active)
    db_session.refresh(other)
    db_session.refresh(inactive)

    mapping = UserStoreMap(line_user_id="U_mapped_user", store_id=other.id)
    db_session.add(mapping)
    db_session.commit()

    yield {"active": active, "other": other, "inactive": inactive}

    db_session.query(UserStoreMap).delete()
    db_session.query(Store).delete()
    db_session.commit()


def test_explicit_store_id_wins(db_session, seeded_stores_and_mapping):
    from app.domain.store_resolver import resolve_store

    s = resolve_store(db_session, line_user_id="U_mapped_user", store_id_param="ST001")
    assert s.code == "ST001"


def test_user_store_map_fallback(db_session, seeded_stores_and_mapping):
    from app.domain.store_resolver import resolve_store

    s = resolve_store(db_session, line_user_id="U_mapped_user", store_id_param=None)
    assert s.code == "ST002"  # via user_store_map


def test_neither_resolves_raises(db_session, seeded_stores_and_mapping):
    from app.domain.store_resolver import resolve_store, StoreNotResolved

    with pytest.raises(StoreNotResolved):
        resolve_store(db_session, line_user_id="U_unknown_user", store_id_param=None)


def test_unknown_store_id_raises(db_session, seeded_stores_and_mapping):
    from app.domain.store_resolver import resolve_store, StoreNotResolved

    with pytest.raises(StoreNotResolved):
        resolve_store(db_session, line_user_id="U_mapped_user", store_id_param="ST_GHOST")


def test_inactive_store_id_raises(db_session, seeded_stores_and_mapping):
    from app.domain.store_resolver import resolve_store, StoreNotResolved

    with pytest.raises(StoreNotResolved):
        resolve_store(db_session, line_user_id="U_mapped_user", store_id_param="ST999")
