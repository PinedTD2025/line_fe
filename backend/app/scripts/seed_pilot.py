"""Seed a pilot Store + (optional) UserStoreMap entry for Phase 2 smoke.

Idempotent — re-running won't duplicate.

Usage:
    python -m app.scripts.seed_pilot                              # store only
    python -m app.scripts.seed_pilot --line-user-id U073dcd5e…    # store + map

Spec refs: BRD §3, Architecture §6, PHASE_2_TASKS Block 5.
"""

from __future__ import annotations

import argparse
import sys

from app.db.base import get_session_local
from app.db.models import Store, UserStoreMap

PILOT_STORE_CODE = "ST001"
PILOT_STORE_NAME = "Pilot Store 1"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed a pilot store + optional user mapping.")
    parser.add_argument(
        "--line-user-id",
        help="If provided, create a UserStoreMap row binding this LINE userId to the pilot store.",
        default=None,
    )
    parser.add_argument(
        "--code",
        default=PILOT_STORE_CODE,
        help=f"Store code (default: {PILOT_STORE_CODE}).",
    )
    parser.add_argument(
        "--name",
        default=PILOT_STORE_NAME,
        help=f"Store display name (default: {PILOT_STORE_NAME}).",
    )
    args = parser.parse_args(argv)

    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        store = db.query(Store).filter(Store.code == args.code).first()
        if store:
            print(f"Store already exists: id={store.id} code={store.code!r} active={store.active}")
        else:
            store = Store(code=args.code, name=args.name, active=True)
            db.add(store)
            db.commit()
            db.refresh(store)
            print(f"Created Store: id={store.id} code={store.code!r} name={store.name!r}")

        if args.line_user_id:
            existing = (
                db.query(UserStoreMap)
                .filter(UserStoreMap.line_user_id == args.line_user_id)
                .first()
            )
            if existing:
                print(
                    f"UserStoreMap already exists for {args.line_user_id!r} → store_id={existing.store_id}"
                )
            else:
                m = UserStoreMap(line_user_id=args.line_user_id, store_id=store.id)
                db.add(m)
                db.commit()
                print(
                    f"Mapped LINE user {args.line_user_id!r} → store_id={store.id} ({store.code})"
                )

        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
