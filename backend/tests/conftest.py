"""Shared pytest fixtures.

Sets test environment BEFORE any `app.*` import so settings load with the right values.
"""

from __future__ import annotations

import os
from pathlib import Path

# --- env must be set before any app import ---
BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DB_PATH = BACKEND_DIR / "test_app.db"

os.environ["APP_ENV"] = "dev"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["STORAGE_BACKEND"] = "noop"
os.environ["STORAGE_SINK_SECRET"] = "x" * 64
os.environ["ALLOWED_ORIGINS"] = "http://localhost:5273"
os.environ["LIFF_CHANNEL_ID"] = "test_channel"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(autouse=True, scope="session")
def _setup_database():
    """Run Alembic migrations against a fresh test SQLite DB once per session."""
    from alembic import command
    from alembic.config import Config

    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{TEST_DB_PATH}")
    command.upgrade(alembic_cfg, "head")

    yield

    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture
def client():
    """FastAPI TestClient bound to the app with test env applied."""
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def db_session():
    """Yields a SQLAlchemy session connected to the test DB."""
    from app.db.base import get_session_local

    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def seeded_api_key(db_session):
    """Create one active API key in the test DB; returns (raw_key, db_row)."""
    from app.core.security import hash_api_key
    from app.db.models import ApiKey

    raw = "test-raw-key-abc123"
    row = ApiKey(name="test-key", key_hash=hash_api_key(raw), active=True)
    db_session.add(row)
    db_session.commit()
    db_session.refresh(row)
    yield raw, row
    db_session.delete(row)
    db_session.commit()


@pytest.fixture
def inactive_api_key(db_session):
    """Create one inactive API key; returns the raw key string."""
    from app.core.security import hash_api_key
    from app.db.models import ApiKey

    raw = "test-inactive-key-xyz789"
    row = ApiKey(name="inactive-key", key_hash=hash_api_key(raw), active=False)
    db_session.add(row)
    db_session.commit()
    yield raw
    db_session.delete(row)
    db_session.commit()
