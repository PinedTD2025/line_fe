"""Resolve which `Store` a LIFF request belongs to.

Spec ref: Architecture §7.2.

Priority:
1. Explicit `storeId` query param → validate it exists + is active.
2. Fallback to `user_store_map` lookup by `line_user_id`.
3. Else raise `StoreNotResolved` (mapped to HTTP 409 by the router).
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.db.models import Store, UserStoreMap


class StoreNotResolved(Exception):
    """Raised when neither the explicit `storeId` nor the user's mapping resolves
    to an active `Store`."""


def resolve_store(
    db: Session,
    line_user_id: str,
    store_id_param: Optional[str],
) -> Store:
    if store_id_param:
        s = (
            db.query(Store)
            .filter(Store.code == store_id_param, Store.active.is_(True))
            .first()
        )
        if not s:
            raise StoreNotResolved(
                f"storeId={store_id_param!r} not found or inactive"
            )
        return s

    mapping = (
        db.query(UserStoreMap)
        .filter(UserStoreMap.line_user_id == line_user_id)
        .first()
    )
    if not mapping:
        raise StoreNotResolved(
            f"no user_store_map entry for line_user_id={line_user_id!r} and no storeId param"
        )

    s = (
        db.query(Store)
        .filter(Store.id == mapping.store_id, Store.active.is_(True))
        .first()
    )
    if not s:
        raise StoreNotResolved(
            f"user_store_map points to inactive/missing store_id={mapping.store_id}"
        )
    return s
