"""Pydantic schemas for the comment endpoint.

Spec ref: BRD §4.2, Architecture §5.1.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    shift_override: Optional[Literal["morning", "afternoon"]] = None


class CommentCreated(BaseModel):
    comment_id: int
