"""Block 5.5 — LIFF stub verifier + startup-bypass-guard tests.

Spec refs:
- Architecture §11 (dev bypass + startup hard-fail)
- PHASE_0_TASKS Block 5.5
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient


@pytest.fixture
def liff_protected_client():
    """A throwaway app with one LIFF-gated route."""
    from app.core.security import require_liff_user, LIFFUser

    app = FastAPI()

    @app.get("/me")
    def me(user: LIFFUser = Depends(require_liff_user)):
        return {"line_user_id": user.line_user_id}

    return TestClient(app)


def test_stub_accepts_devUserId_in_dev_mode(liff_protected_client):
    r = liff_protected_client.get("/me?devUserId=Utest123")
    assert r.status_code == 200
    assert r.json() == {"line_user_id": "Utest123"}


def test_stub_rejects_missing_devUserId_in_dev_mode(liff_protected_client):
    r = liff_protected_client.get("/me")
    assert r.status_code == 401


def test_stub_rejects_when_app_env_is_not_dev(monkeypatch):
    """When APP_ENV != dev, the stub must refuse (real verifier ships in Phase 2)."""
    from app.core.security import StubLIFFVerifier

    verifier = StubLIFFVerifier(app_env="prod")
    with pytest.raises(Exception):
        verifier.verify(token=None, dev_user_id="Utest123")


def test_startup_check_rejects_noop_without_secret():
    """Boot must hard-fail if STORAGE_BACKEND=noop and STORAGE_SINK_SECRET is empty."""
    from app.core.security import startup_security_checks
    from app.core.config import Settings

    bad = Settings(
        app_env="dev",
        storage_backend="noop",
        storage_sink_secret="",
    )
    with pytest.raises(RuntimeError, match="STORAGE_SINK_SECRET"):
        startup_security_checks(bad)


def test_startup_check_rejects_gcs_without_bucket():
    """Boot must hard-fail if STORAGE_BACKEND=gcs but GCS_BUCKET is empty."""
    from app.core.security import startup_security_checks
    from app.core.config import Settings

    bad = Settings(
        app_env="dev",
        storage_backend="gcs",
        gcs_bucket="",
        gcs_signer_sa_json="/tmp/some.json",
    )
    with pytest.raises(RuntimeError, match="GCS_BUCKET"):
        startup_security_checks(bad)


def test_startup_check_passes_for_valid_noop():
    """The valid noop config used in tests must pass startup checks."""
    from app.core.security import startup_security_checks
    from app.core.config import Settings

    ok = Settings(
        app_env="dev",
        storage_backend="noop",
        storage_sink_secret="x" * 64,
    )
    startup_security_checks(ok)  # must not raise
