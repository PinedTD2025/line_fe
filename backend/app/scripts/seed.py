"""Dev seed script — creates one active API key and prints the raw value once.

Spec ref: PHASE_0_TASKS Block 4.6.

Run with (venv active):
    python -m app.scripts.seed
"""

from __future__ import annotations

import secrets
import sys

from app.core.security import hash_api_key
from app.db.base import get_session_local
from app.db.models import ApiKey


def main() -> int:
    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        existing = (
            db.query(ApiKey)
            .filter(ApiKey.name == "dev-key", ApiKey.active.is_(True))
            .first()
        )
        if existing:
            print(
                "An active 'dev-key' already exists. Rotate it by deactivating "
                "the old row and rerunning this script.",
                file=sys.stderr,
            )
            return 1

        raw = "dev_" + secrets.token_urlsafe(32)
        row = ApiKey(name="dev-key", key_hash=hash_api_key(raw), active=True)
        db.add(row)
        db.commit()
        db.refresh(row)

        print("=== DEV API KEY CREATED ===")
        print(f"id:   {row.id}")
        print(f"name: {row.name}")
        print(f"key:  {raw}")
        print()
        print("Save the key now — it will not be displayed again.")
        print("Use it via the `X-API-Key` header against /api/v1/acknowledgements.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
