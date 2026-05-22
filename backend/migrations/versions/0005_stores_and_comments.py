"""create stores, user_store_map, comments

Revision ID: 0005_stores_and_comments
Revises: 0004_acks_api_key_nullable
Create Date: 2026-05-22

Phase 2 / Block 1.2 — store identity + comment-form storage.
Spec refs: BRD §4.2, Architecture §6.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0005_stores_and_comments"
down_revision: Union[str, None] = "0004_acks_api_key_nullable"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "stores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("code", name="uq_stores_code"),
    )

    op.create_table(
        "user_store_map",
        sa.Column("line_user_id", sa.String(), primary_key=True),
        sa.Column(
            "store_id", sa.Integer(), sa.ForeignKey("stores.id"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "comments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "store_id", sa.Integer(), sa.ForeignKey("stores.id"), nullable=False
        ),
        sa.Column("line_user_id", sa.String(), nullable=False),
        sa.Column("submission_date", sa.Date(), nullable=False),
        sa.Column("shift", sa.String(), nullable=False),
        sa.Column(
            "shift_overridden",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_comments_line_user_id", "comments", ["line_user_id"]
    )
    op.create_index(
        "ix_comments_store_date_shift",
        "comments",
        ["store_id", "submission_date", "shift"],
    )


def downgrade() -> None:
    op.drop_index("ix_comments_store_date_shift", table_name="comments")
    op.drop_index("ix_comments_line_user_id", table_name="comments")
    op.drop_table("comments")
    op.drop_table("user_store_map")
    op.drop_table("stores")
