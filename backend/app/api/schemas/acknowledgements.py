"""Pydantic schemas for the acknowledgement endpoint.

Spec ref: BRD §4.3, Architecture §5.2.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class AcknowledgementCreate(BaseModel):
    """Body for the server-to-server endpoint (§5.2.a)."""

    line_user_id: str = Field(min_length=1, max_length=128)
    button_id: Optional[str] = Field(default=None, max_length=128)
    context: Optional[dict[str, Any]] = None
    client_timestamp: datetime


class LIFFAcknowledgementCreate(BaseModel):
    """Body for the LIFF-authenticated endpoint (§5.2.b).

    `line_user_id` is **not** in the body — it comes from the verified token's
    `sub` claim. `context` is the natural home for `store_id` (URL param) and
    chat context (`type`/`groupId`/`roomId` from `liff.getContext()`).
    """

    button_id: Optional[str] = Field(default=None, max_length=128)
    context: Optional[dict[str, Any]] = None
    client_timestamp: datetime


class AcknowledgementCreated(BaseModel):
    ack_id: int
