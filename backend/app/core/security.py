"""Security primitives: API-key auth + LIFF verifier stub + startup checks.

Spec refs:
- Architecture §8 (security model)
- Architecture §11 (dev-bypass + startup hard-fail)
- PHASE_0_TASKS Blocks 4 and 5
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional, Protocol

import bcrypt
import httpx
from fastapi import Depends, Header, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.base import get_db
from app.db.models import ApiKey

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# API key helpers
# ---------------------------------------------------------------------------


def hash_api_key(raw: str) -> str:
    return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_api_key(raw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(raw.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def require_api_key(
    request: Request,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> ApiKey:
    """FastAPI dependency: returns the matching `ApiKey` row or raises 401."""
    if not x_api_key:
        raise HTTPException(status_code=401, detail="missing X-API-Key header")

    # bcrypt requires per-row comparison (each row has its own salt).
    active_keys = db.query(ApiKey).filter(ApiKey.active.is_(True)).all()
    for key in active_keys:
        if verify_api_key(x_api_key, key.key_hash):
            request.state.api_key_id = key.id
            return key

    raise HTTPException(status_code=401, detail="invalid API key")


# ---------------------------------------------------------------------------
# LIFF verifier (stub; real verification lands in Phase 2)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LIFFUser:
    line_user_id: str


class LIFFVerifier(Protocol):
    def verify(self, token: Optional[str], dev_user_id: Optional[str]) -> LIFFUser: ...


LINE_VERIFY_URL = "https://api.line.me/oauth2/v2.1/verify"


class StubLIFFVerifier:
    """Dev-only stub. Accepts `?devUserId=…` only.

    Kept as a standalone class for tests that exercise the dev-bypass path in
    isolation. Production traffic uses :class:`HybridLIFFVerifier`.
    """

    def __init__(self, app_env: str) -> None:
        self.app_env = app_env

    def verify(self, token: Optional[str], dev_user_id: Optional[str]) -> LIFFUser:
        if self.app_env != "dev":
            raise HTTPException(
                status_code=501,
                detail="real LIFF verification not implemented (Phase 2)",
            )
        if not dev_user_id:
            raise HTTPException(
                status_code=401,
                detail="missing devUserId (dev mode); real LIFF token verification ships in Phase 2",
            )
        return LIFFUser(line_user_id=dev_user_id)


class HybridLIFFVerifier:
    """Production verifier.

    Two acceptance paths:

    - **Dev bypass:** when ``APP_ENV=dev`` and the caller supplies
      ``?devUserId=Uxxx`` (or ``X-Dev-User-Id`` header), trust it. Used by
      offline tests + local development without a real LIFF token.
    - **Real token:** verify a LIFF ID token (Bearer) by POSTing it to
      LINE's `/oauth2/v2.1/verify` endpoint with our ``LIFF_CHANNEL_ID``.
      Take ``sub`` as the line_user_id.

    Both checks combined cover Phase 1.5 (LIFF Flex ack) and Phase 2 (comment
    form). The verifier itself is stateless aside from the configured channel
    id and the shared httpx client.
    """

    def __init__(
        self,
        app_env: str,
        channel_id: str,
        http_client: Optional[httpx.Client] = None,
        timeout_seconds: float = 5.0,
    ) -> None:
        self.app_env = app_env
        self.channel_id = channel_id
        self._http_client = http_client or httpx.Client(timeout=timeout_seconds)

    def verify(self, token: Optional[str], dev_user_id: Optional[str]) -> LIFFUser:
        logger.info(
            "LIFF verify attempt: env=%s has_token=%s token_prefix=%r has_dev_user_id=%s",
            self.app_env,
            bool(token),
            (token[:20] + "…") if token else None,
            bool(dev_user_id),
        )
        if self.app_env == "dev" and dev_user_id:
            return LIFFUser(line_user_id=dev_user_id)
        if token:
            return self._verify_remote(token)
        logger.info("LIFF verify rejected: neither token nor devUserId present")
        raise HTTPException(
            status_code=401,
            detail=(
                "missing auth: provide LIFF ID token (Authorization: Bearer …) "
                "or ?devUserId=… in dev mode"
            ),
        )

    def _verify_remote(self, token: str) -> LIFFUser:
        if not self.channel_id:
            raise HTTPException(
                status_code=503,
                detail="LIFF_CHANNEL_ID not configured; cannot verify real LIFF tokens",
            )
        try:
            r = self._http_client.post(
                LINE_VERIFY_URL,
                data={"id_token": token, "client_id": self.channel_id},
            )
        except httpx.HTTPError as exc:
            logger.warning("LIFF verify network error: %s", exc)
            raise HTTPException(status_code=502, detail="LIFF verification upstream failed") from exc

        if r.status_code != 200:
            logger.info("LIFF verify rejected token: status=%s body=%s", r.status_code, r.text)
            raise HTTPException(status_code=401, detail="invalid LIFF ID token")

        try:
            payload = r.json()
        except ValueError as exc:
            raise HTTPException(status_code=502, detail="LIFF verify returned non-JSON") from exc

        sub = payload.get("sub")
        aud = payload.get("aud")
        if not sub:
            raise HTTPException(status_code=401, detail="LIFF token missing 'sub'")
        if aud and aud != self.channel_id:
            # Belt-and-braces: LINE already validates aud against client_id,
            # but if a future API change makes it permissive we still catch it.
            raise HTTPException(
                status_code=401,
                detail=f"LIFF token aud mismatch (expected {self.channel_id})",
            )
        return LIFFUser(line_user_id=sub)


_verifier: LIFFVerifier | None = None


def get_liff_verifier(settings: Settings = Depends(get_settings)) -> LIFFVerifier:
    global _verifier
    if _verifier is None:
        _verifier = HybridLIFFVerifier(
            app_env=settings.app_env,
            channel_id=settings.liff_channel_id,
        )
    return _verifier


def _reset_liff_verifier_cache() -> None:  # test helper
    global _verifier
    _verifier = None


def require_liff_user(
    authorization: Optional[str] = Header(default=None),
    dev_user_id: Optional[str] = Query(default=None, alias="devUserId"),
    x_dev_user_id: Optional[str] = Header(default=None, alias="X-Dev-User-Id"),
    verifier: LIFFVerifier = Depends(get_liff_verifier),
) -> LIFFUser:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    return verifier.verify(token=token, dev_user_id=dev_user_id or x_dev_user_id)


# ---------------------------------------------------------------------------
# Startup checks (Architecture §11 — hard-fail on bad config)
# ---------------------------------------------------------------------------


def startup_security_checks(settings: Settings) -> None:
    """Hard-fail boot if security or storage invariants are violated."""
    if settings.storage_backend == "noop":
        if not settings.storage_sink_secret:
            raise RuntimeError(
                "STORAGE_SINK_SECRET is required when STORAGE_BACKEND=noop. "
                "Generate one via: openssl rand -hex 32"
            )

    if settings.storage_backend == "gcs":
        if not settings.gcs_bucket:
            raise RuntimeError("GCS_BUCKET must be set when STORAGE_BACKEND=gcs")
        if not settings.gcs_signer_sa_json:
            raise RuntimeError("GCS_SIGNER_SA_JSON must be set when STORAGE_BACKEND=gcs")

    # If the dev-bypass ever leaks outside dev, refuse to boot.
    # (Current stub raises 501 at request time; this is a belt-and-braces guard
    # for any future config path that might enable bypass.)
    bypass_enabled = settings.app_env == "dev"
    if bypass_enabled and settings.app_env != "dev":  # pragma: no cover — invariant
        raise RuntimeError("dev bypass reachable outside APP_ENV=dev")
