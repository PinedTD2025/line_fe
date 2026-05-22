"""Pydantic schema for GET /api/v1/me.

Spec ref: Architecture §5.1.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class StoreOut(BaseModel):
    code: str
    name: str


class MeResponse(BaseModel):
    line_user_id: str
    store: StoreOut
    submission_date: date
    shift: str
