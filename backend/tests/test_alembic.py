"""Block 3.4 — Alembic upgrade smoke test.

Spec refs:
- Architecture §3.3, §6
- PHASE_0_TASKS Block 3.4
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config


BACKEND_DIR = Path(__file__).resolve().parent.parent


def test_alembic_upgrade_head_on_fresh_db():
    """alembic upgrade head must complete cleanly on a virgin SQLite DB."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "fresh.db"
        cfg = Config(str(BACKEND_DIR / "alembic.ini"))
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")

        command.upgrade(cfg, "head")
        assert db_path.exists()


def test_alembic_check_reports_no_pending_changes():
    """`alembic check` reports the models match the migration head."""
    # `alembic check` will exit non-zero if the database schema differs from models.
    # Skipped silently if check isn't supported in this Alembic version.
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    if not hasattr(command, "check"):
        pytest.skip("alembic.command.check not available")

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "fresh.db"
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
        command.upgrade(cfg, "head")
        try:
            command.check(cfg)
        except Exception as e:  # pragma: no cover
            pytest.fail(f"alembic check failed: {e}")
