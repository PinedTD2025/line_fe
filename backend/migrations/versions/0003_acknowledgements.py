"""create acknowledgements table

Revision ID: 0003_acknowledgements
Revises: 0002_api_keys
Create Date: 2026-05-22

Phase 1 / Block 1.2 — `Acknowledgement` table for the write-only ack log.
Spec ref: BRD §4.3, Architecture §5.2, §6.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0003_acknowledgements"
down_revision: Union[str, None] = "0002_api_keys"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "acknowledgements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "api_key_id",
            sa.Integer(),
            sa.ForeignKey("api_keys.id"),
            nullable=False,
        ),
        sa.Column("line_user_id", sa.String(), nullable=False),
        sa.Column("button_id", sa.String(), nullable=True),
        sa.Column("context_json", sa.Text(), nullable=True),
        sa.Column("client_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "server_timestamp",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "line_user_id",
            "button_id",
            "client_timestamp",
            name="uq_ack_user_button_clientts",
        ),
    )
    op.create_index(
        "ix_acknowledgements_line_user_id",
        "acknowledgements",
        ["line_user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_acknowledgements_line_user_id", table_name="acknowledgements")
    op.drop_table("acknowledgements")
