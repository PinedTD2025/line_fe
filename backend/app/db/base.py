"""SQLAlchemy 2.x base + session factory.

Spec ref: Architecture §3.3, §6.
"""

from __future__ import annotations

from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
_SessionLocal: sessionmaker | None = None


def _engine_kwargs(database_url: str) -> dict:
    kwargs: dict = {}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return kwargs


def _enable_sqlite_pragmas(dbapi_conn, _connection_record) -> None:
    """Per-connection pragmas: WAL for concurrent reader+writer, longer busy_timeout
    so transient locks (e.g. another shell holding a reader) don't fail writes."""
    cursor = dbapi_conn.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA synchronous=NORMAL")
    finally:
        cursor.close()


def get_engine() -> Engine:
    global _engine, _SessionLocal
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(settings.database_url, **_engine_kwargs(settings.database_url))
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)

        # Only meaningful for SQLite; for Postgres `event.listen` is a no-op
        # because the "connect" event fires but the SQL is dialect-specific.
        if settings.database_url.startswith("sqlite"):
            event.listen(_engine, "connect", _enable_sqlite_pragmas)
    return _engine


def get_session_local() -> sessionmaker:
    if _SessionLocal is None:
        get_engine()
    assert _SessionLocal is not None
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
