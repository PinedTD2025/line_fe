"""SQLAlchemy ORM models.

Spec ref: Architecture §6.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    key_hash: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Acknowledgement(Base):
    __tablename__ = "acknowledgements"
    __table_args__ = (
        # Idempotency: replaying the same (user, button, client_ts) is a no-op.
        # SQLite treats NULL `button_id` as distinct, which is fine — events
        # without a button id are not idempotency-protected.
        UniqueConstraint(
            "line_user_id",
            "button_id",
            "client_timestamp",
            name="uq_ack_user_button_clientts",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    api_key_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("api_keys.id"), nullable=True
    )
    line_user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    button_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    context_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    client_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    server_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
