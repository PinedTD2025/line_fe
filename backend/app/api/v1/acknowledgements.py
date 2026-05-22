"""POST /api/v1/acknowledgements — write-only click log.

Spec refs: BRD §4.3, Architecture §5.2.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas.acknowledgements import (
    AcknowledgementCreate,
    AcknowledgementCreated,
    LIFFAcknowledgementCreate,
)
from app.core.security import LIFFUser, require_api_key, require_liff_user
from app.db.base import get_db
from app.db.models import Acknowledgement, ApiKey

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/acknowledgements", tags=["acknowledgements"])


@router.post(
    "",
    response_model=AcknowledgementCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Log a click acknowledgement from the external Flex Message system",
    responses={
        200: {
            "description": "Idempotent replay — the original ack id is returned",
            "model": AcknowledgementCreated,
        },
        401: {"description": "Missing or invalid X-API-Key"},
        422: {"description": "Validation error"},
    },
)
def create_acknowledgement(
    payload: AcknowledgementCreate,
    response: Response,
    api_key: ApiKey = Depends(require_api_key),
    db: Session = Depends(get_db),
) -> AcknowledgementCreated:
    """Persist a click event. Idempotent on `(line_user_id, button_id, client_timestamp)`."""
    row = Acknowledgement(
        api_key_id=api_key.id,
        line_user_id=payload.line_user_id,
        button_id=payload.button_id,
        context_json=(
            json.dumps(payload.context, ensure_ascii=False)
            if payload.context is not None
            else None
        ),
        client_timestamp=payload.client_timestamp,
        server_timestamp=datetime.now(timezone.utc),
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Idempotency: same (user, button, client_ts) already logged.
        existing = (
            db.query(Acknowledgement)
            .filter(
                Acknowledgement.line_user_id == payload.line_user_id,
                Acknowledgement.button_id == payload.button_id,
                Acknowledgement.client_timestamp == payload.client_timestamp,
            )
            .one()
        )
        response.status_code = status.HTTP_200_OK
        logger.info(
            "ack idempotent replay",
            extra={"ack_id": existing.id, "api_key_id": api_key.id},
        )
        return AcknowledgementCreated(ack_id=existing.id)

    db.refresh(row)
    logger.info(
        "ack created",
        extra={"ack_id": row.id, "api_key_id": api_key.id},
    )
    return AcknowledgementCreated(ack_id=row.id)


@router.post(
    "/liff",
    response_model=AcknowledgementCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Log a click acknowledgement from the LIFF /ack page (Pattern A)",
    responses={
        200: {
            "description": "Idempotent replay — the original ack id is returned",
            "model": AcknowledgementCreated,
        },
        401: {"description": "Missing/invalid LIFF ID token (or `devUserId` in dev)"},
        422: {"description": "Validation error"},
    },
)
def create_acknowledgement_via_liff(
    payload: LIFFAcknowledgementCreate,
    response: Response,
    user: LIFFUser = Depends(require_liff_user),
    db: Session = Depends(get_db),
) -> AcknowledgementCreated:
    """LIFF-authenticated ack write.

    Identity comes from the verified LIFF ID token's ``sub`` claim
    (or the dev-bypass ``?devUserId=``). `api_key_id` is stored as ``NULL``
    for these rows. Idempotency rule and response shape match the
    server-to-server endpoint.
    """
    row = Acknowledgement(
        api_key_id=None,
        line_user_id=user.line_user_id,
        button_id=payload.button_id,
        context_json=(
            json.dumps(payload.context, ensure_ascii=False)
            if payload.context is not None
            else None
        ),
        client_timestamp=payload.client_timestamp,
        server_timestamp=datetime.now(timezone.utc),
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = (
            db.query(Acknowledgement)
            .filter(
                Acknowledgement.line_user_id == user.line_user_id,
                Acknowledgement.button_id == payload.button_id,
                Acknowledgement.client_timestamp == payload.client_timestamp,
            )
            .one()
        )
        response.status_code = status.HTTP_200_OK
        logger.info(
            "ack liff idempotent replay",
            extra={"ack_id": existing.id, "line_user_id": user.line_user_id},
        )
        return AcknowledgementCreated(ack_id=existing.id)

    db.refresh(row)
    logger.info(
        "ack liff created",
        extra={"ack_id": row.id, "line_user_id": user.line_user_id},
    )
    return AcknowledgementCreated(ack_id=row.id)
