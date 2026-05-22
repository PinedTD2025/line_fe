"""POST /api/v1/comments — free-text comment tied to store/date/shift.

Spec refs: BRD §4.2, Architecture §5.1, §7.1, §7.2.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.schemas.comments import CommentCreate, CommentCreated
from app.core.security import LIFFUser, require_liff_user
from app.db.base import get_db
from app.db.models import Comment
from app.domain.shift import derive_shift_and_date
from app.domain.store_resolver import StoreNotResolved, resolve_store

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/comments", tags=["comments"])


@router.post(
    "",
    response_model=CommentCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a free-text comment for the current store/date/shift",
    responses={
        401: {"description": "Missing/invalid LIFF ID token (or `devUserId` in dev)"},
        409: {"description": "Store could not be resolved (STORE_NOT_RESOLVED)"},
        422: {"description": "Validation error"},
    },
)
def create_comment(
    payload: CommentCreate,
    user: LIFFUser = Depends(require_liff_user),
    db: Session = Depends(get_db),
    store_id_param: Optional[str] = Query(default=None, alias="storeId"),
) -> CommentCreated:
    try:
        store = resolve_store(db, user.line_user_id, store_id_param)
    except StoreNotResolved as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    derived_shift, submission_date = derive_shift_and_date(datetime.now(timezone.utc))
    shift = payload.shift_override or derived_shift
    shift_overridden = bool(payload.shift_override)

    row = Comment(
        store_id=store.id,
        line_user_id=user.line_user_id,
        submission_date=submission_date,
        shift=shift,
        shift_overridden=shift_overridden,
        body=payload.body,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    logger.info(
        "comment created",
        extra={
            "comment_id": row.id,
            "store_id": store.id,
            "line_user_id": user.line_user_id,
            "shift": shift,
            "shift_overridden": shift_overridden,
        },
    )
    return CommentCreated(comment_id=row.id)
