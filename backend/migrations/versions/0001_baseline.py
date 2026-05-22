"""baseline (empty)

Revision ID: 0001_baseline
Revises:
Create Date: 2026-05-22

Block 3.3 — establishes the Alembic version chain. No schema changes.
"""

from __future__ import annotations

from typing import Sequence, Union


revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
