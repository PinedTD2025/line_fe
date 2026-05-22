"""Pluggable storage backend.

Spec ref: Architecture §3.4.

`NoopStorage` is the default during the v1 build (no GCS credentials required).
`GCSStorage` is the handover target — data engineering team flips
`STORAGE_BACKEND=gcs` once the real bucket + SA exist.

Both backends expose the same `issue_upload_url` / `delete_object` interface so
the swap is a config change, not a code change.

For Phase 0 we only need `is_ready()` to back `/readyz`. The full URL-issuing
methods land in Phase 3 with the image upload feature.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from app.core.config import Settings


class StorageBackend(ABC):
    @abstractmethod
    def is_ready(self) -> None:
        """Raise if the backend is not ready to serve uploads."""


class NoopStorage(StorageBackend):
    def is_ready(self) -> None:
        return


class GCSStorage(StorageBackend):
    def __init__(self, sa_json_path: str, bucket: str) -> None:
        self.sa_json_path = sa_json_path
        self.bucket = bucket

    def is_ready(self) -> None:
        if not self.bucket:
            raise RuntimeError("GCS_BUCKET not configured")
        if not self.sa_json_path:
            raise RuntimeError("GCS_SIGNER_SA_JSON not configured")
        if not Path(self.sa_json_path).exists():
            raise RuntimeError(f"GCS SA JSON not found at {self.sa_json_path}")


def get_storage_backend(settings: Settings) -> StorageBackend:
    if settings.storage_backend == "noop":
        return NoopStorage()
    if settings.storage_backend == "gcs":
        return GCSStorage(
            sa_json_path=settings.gcs_signer_sa_json,
            bucket=settings.gcs_bucket,
        )
    raise RuntimeError(f"Unknown STORAGE_BACKEND: {settings.storage_backend}")
