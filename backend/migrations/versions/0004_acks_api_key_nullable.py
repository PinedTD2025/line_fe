"""make acknowledgements.api_key_id nullable

Revision ID: 0004_acks_api_key_nullable
Revises: 0003_acknowledgements
Create Date: 2026-05-22

Phase 1.5 / Block 6.1 — LIFF-authenticated rows have no `api_key_id`.
Spec ref: BRD §4.3.b, Architecture §5.2.b + §6.

SQLite can't alter a column's nullability in place, so Alembic batch mode
rebuilds the table while preserving constraints and the unique index.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0004_acks_api_key_nullable"
down_revision: Union[str, None] = "0003_acknowledgements"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("acknowledgements") as batch_op:
        batch_op.alter_column(
            "api_key_id",
            existing_type=sa.Integer(),
            nullable=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("acknowledgements") as batch_op:
        batch_op.alter_column(
            "api_key_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
