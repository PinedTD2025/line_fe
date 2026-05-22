# Phase 2 — Comment Form: Action-Level Task Breakdown

**Version:** 1.0
**Status:** Closed-out 2026-05-22 — phone smoke passed; clear to start Phase 3
**Date:** 2026-05-22
**Parent:** [`docs/development-plan/v1/DEVELOPMENT_PLAN.md`](DEVELOPMENT_PLAN.md) (Phase 2 §)
**Goal:** Ship the simplest LIFF page end-to-end — a free-text comment tied to store/date/shift — so the LIFF + store-resolution + shift-derivation + DB pipeline is proven before Phase 3's heavier image-upload work.

Per [`CLAUDE.md`](../../../CLAUDE.md): spec-driven, tests first, venv mandatory, every change logged.

---

## Block 0 — Prereqs (carried over from earlier phases)

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 0.1 | Real LIFF token verification (`HybridLIFFVerifier`) | AI | DONE | Phase 1.5 |
| 0.2 | LIFF SDK init at app root (`LIFFBootstrap`) | AI | DONE | Phase 1.5 |
| 0.3 | LIFF endpoint URL = bare ngrok origin, `openid` scope enabled | USER | DONE | Phase 1.5 smoke |
| 0.4 | SQLite WAL + busy_timeout configured | AI | DONE | Phase 1.5 |

---

## Block 1 — Schema + migrations (AI, tests first)

Adds `stores`, `user_store_map`, `comments` per Architecture §6.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 1.1 | Add `Store`, `UserStoreMap`, `Comment` ORM models to `backend/app/db/models.py` per Architecture §6 | AI | DONE | |
| 1.2 | Alembic migration `0005_stores_and_comments.py` — creates `stores`, `user_store_map`, `comments`; FK on `user_store_map.store_id` and `comments.store_id` | AI | DONE | |
| 1.3 | **Tests first** — extend `test_alembic.py` with a smoke that the new tables exist after `alembic upgrade head` | AI | DONE | |

---

## Block 2 — Domain logic (AI, tests first)

Pure functions for shift derivation + store resolution. Architecture §7.1 + §7.2.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 2.1 | **Tests first** — `backend/tests/test_shift.py`: morning (05:00–15:00), afternoon (15:00–24:00), afternoon-rolling-into-tomorrow (00:00–03:00 → previous calendar date), boundary cases at 05:00 / 15:00 / 03:00 | AI | DONE | All math in `Asia/Bangkok`. |
| 2.2 | `app/domain/shift.py` — `derive_shift_and_date(now_utc: datetime) -> (shift, submission_date)` | AI | DONE | |
| 2.3 | **Tests first** — `backend/tests/test_store_resolver.py`: explicit `storeId` resolves, fallback to `user_store_map` resolves, neither resolves → raise `StoreNotResolved` (mapped to 409) | AI | DONE | |
| 2.4 | `app/domain/store_resolver.py` — `resolve_store(db, line_user_id, store_id_param)` → `Store` row or raises | AI | DONE | |

---

## Block 3 — `GET /api/v1/me` (AI, tests first)

Resolved context for the LIFF page on mount.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 3.1 | Pydantic response schema in `app/api/schemas/me.py` — `MeResponse { line_user_id, store: {code, name}, submission_date, shift }` | AI | DONE | |
| 3.2 | **Tests first** — `backend/tests/test_me.py`: missing LIFF auth → 401; dev mode + `?devUserId=` with mapped user → 200 with correct store/shift; `?storeId=ST001` overrides the mapping; unknown store → 409 `STORE_NOT_RESOLVED` | AI | DONE | |
| 3.3 | Router `app/api/v1/me.py` — `GET /me` depends on `require_liff_user`, calls `resolve_store` + `derive_shift_and_date`, returns the resolved context | AI | DONE | |
| 3.4 | Wire into `app/main.py` under `/api/v1` | AI | DONE | |

---

## Block 4 — `POST /api/v1/comments` (AI, tests first)

The actual write path for the comment form.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 4.1 | Pydantic schemas in `app/api/schemas/comments.py` — `CommentCreate { body, shift_override? }` + `CommentCreated { comment_id }` | AI | DONE | `body` 1–2000 chars per BRD §4.2. |
| 4.2 | **Tests first** — `backend/tests/test_comments.py`: 401 missing auth; 201 valid body; 422 missing body / body too long; shift override flag is honored; record persisted with correct store/date/shift/`line_user_id` | AI | DONE | |
| 4.3 | Router `app/api/v1/comments.py` — depends on `require_liff_user`, calls `resolve_store` + `derive_shift_and_date` (applying override), inserts row | AI | DONE | |
| 4.4 | Wire into `app/main.py` | AI | DONE | |

---

## Block 5 — Seed script (AI)

Pilot store + dev user mapping so the smoke test works end-to-end.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 5.1 | Extend `app/scripts/seed.py` (or new `seed_pilot.py`) to create one `Store(code='ST001', name='Pilot Store 1', active=True)` and a `UserStoreMap` entry for the user's real LINE userId | AI | DONE | Idempotent — skip if rows already exist. |
| 5.2 | USER runs the seed once with their real LIFF user id (or passes it via env / arg) | USER | DONE | AI ran during local smoke: `Store(code='ST001', name='Pilot Store 1')` + `UserStoreMap(line_user_id='U073dcd5e78b8f4db7bab98653586104a' → ST001)`. |

---

## Block 6 — Frontend CommentPage (AI, tests first)

Lift the AckPage pattern (LIFF init via LIFFBootstrap → form with diagnostics on error).

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 6.1 | **Tests first** — `frontend/src/__tests__/commentPage.test.tsx`: renders form with store/shift badge after `/me` resolves; submit button disabled while body is empty or in-flight; valid submit → success state with "submit another" affordance; server error renders Diagnostics pane | AI | DONE | Mock `@line/liff` + fetch like AckPage tests. |
| 6.2 | Update `frontend/src/pages/CommentPage.tsx` from stub to real form: on mount call `/api/v1/me` (Bearer token from LIFF), show store + shift, allow shift override, textarea + char counter (0/2000), submit → `POST /api/v1/comments`, success state | AI | DONE | Reuse `useRef` once-fire guard from AckPage. |
| 6.3 | Small reusable `<ShiftBadge>` component — used here and again in Phase 3 | AI | DONE | |

---

## Block 7 — Smoke

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 7.1 | Local `curl` smoke: `GET /api/v1/me?devUserId=…` + `POST /api/v1/comments?devUserId=…` both return 200/201 with correct store/shift | AI | DONE | |
| 7.2 | Real phone smoke: open `https://liff.line.me/<LIFF_ID>/comment?storeId=ST001` in LINE, submit a comment, verify row in DB | USER | DONE | Confirmed 2026-05-22. |

---

## Block 8 — Exit gate

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 8.1 | All tests green (`pytest`, `vitest`) | USER + AI | DONE | 60 backend + 8 frontend tests green. |
| 8.2 | Update `DEVELOPMENT_PLAN.md` Phase 2 with retro | AI | DONE | |
| 8.3 | CHANGELOG entry | AI | DONE | |
| 8.4 | Sign-off → "Phase 2 done; clear to start Phase 3 (image upload)" | USER | DONE | Confirmed 2026-05-22. |

---

## Phase 2 exit criteria (recap from Plan §Phase 2)

- [ ] Pilot test user, opening the LIFF link with `?storeId=`, submits a comment → row lands with correct store/date/shift/`line_user_id`.
- [ ] Override flips the stored `shift` and sets `shift_overridden=true`.
- [ ] Bad/expired/wrong-aud LIFF token → 401.
- [ ] Tested on real LINE in-app browser on at least one device.

---

## Open carry-overs from earlier phases (not gating Phase 2)

- Block 5.2 (Phase 1) — hand off `FLEX_MESSAGE_ACK.md` to the Flex Message team.
