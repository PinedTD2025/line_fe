"""GET /api/v1/me — resolved LIFF user context (store + date + shift).

Spec refs: Architecture §5.1, §7.1, §7.2.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.schemas.me import MeResponse, StoreOut
from app.core.security import LIFFUser, require_liff_user
from app.db.base import get_db
from app.domain.shift import derive_shift_and_date
from app.domain.store_resolver import StoreNotResolved, resolve_store

router = APIRouter(tags=["me"])


@router.get("/me", response_model=MeResponse)
def get_me(
    user: LIFFUser = Depends(require_liff_user),
    db: Session = Depends(get_db),
    store_id_param: Optional[str] = Query(default=None, alias="storeId"),
) -> MeResponse:
    """Returns the resolved per-request context for the LIFF UI on mount."""
    try:
        store = resolve_store(db, user.line_user_id, store_id_param)
    except StoreNotResolved as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    shift, submission_date = derive_shift_and_date(datetime.now(timezone.utc))
    return MeResponse(
        line_user_id=user.line_user_id,
        store=StoreOut(code=store.code, name=store.name),
        submission_date=submission_date,
        shift=shift,
    )
