# Phase 1 — Acknowledgement API: Action-Level Task Breakdown

**Version:** 1.0
**Status:** Active
**Date:** 2026-05-22
**Parent:** [`docs/development-plan/v1/DEVELOPMENT_PLAN.md`](DEVELOPMENT_PLAN.md) (Phase 1 §)
**Goal:** Ship `POST /api/v1/acknowledgements` so the external LINE Flex Message team can integrate. Write-only log of who clicked / when.

Per [`CLAUDE.md`](../../../CLAUDE.md): spec-driven, tests first, venv mandatory, every change logged.

---

## Block 0 — Prereqs

Most prereqs carry over from Phase 0.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 0.1 | Backend venv + deps available | USER | DONE | Phase 0 Block 2 |
| 0.2 | API-key primitive (model, migration, `require_api_key` dep) | AI | DONE | Phase 0 Block 4 |
| 0.3 | Dev `ApiKey` exists in `backend/app.db` | USER | DONE | Phase 0 Block 4.8; raw key saved by user |
| 0.4 | uvicorn + Vite + ngrok running locally | USER | DONE | Phase 0 Block 7 |

---

## Block 1 — Acknowledgement persistence (AI, tests first)

Schema + Alembic migration. No HTTP surface yet.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 1.1 | Add `Acknowledgement` ORM model to `backend/app/db/models.py` per Architecture §6 — columns: `id`, `api_key_id` (FK → `api_keys.id`), `line_user_id`, `button_id` (nullable), `context_json` (nullable), `client_timestamp`, `server_timestamp`, `created_at` | AI | DONE | Includes `UniqueConstraint(line_user_id, button_id, client_timestamp)` for idempotency. |
| 1.2 | Alembic migration `0003_acknowledgements.py` — create table + unique index on `(line_user_id, button_id, client_timestamp)` to enable idempotency (NULLs in `button_id` are treated as distinct by SQLite, which is the intended behaviour) | AI | DONE | Migration also indexes `line_user_id` for the eventual read APIs. |
| 1.3 | **Tests first** — model-existence smoke folded into `test_acknowledgements.py::test_valid_request_returns_201_with_ack_id` (queries the model after insert) | AI | DONE | Block 2.2 tests cover behavior — separate model-smoke test would be redundant. |

---

## Block 2 — `POST /api/v1/acknowledgements` (AI, tests first)

The endpoint itself + auth + validation.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 2.1 | Add Pydantic schemas in `backend/app/api/schemas/acknowledgements.py`: `AcknowledgementCreate` (request) + `AcknowledgementCreated` (response) | AI | DONE | |
| 2.2 | **Tests first** — `backend/tests/test_acknowledgements.py` covers: missing `X-API-Key` → 401; bad key → 401; inactive key → 401; valid key + valid body → 201 with `ack_id`; valid key + missing required field → 422; valid key + same `(line_user_id, button_id, client_timestamp)` twice → idempotent return of the original row (status 200); button_id optional; context optional | AI | DONE | 8 cases. |
| 2.3 | Implement the router in `backend/app/api/v1/acknowledgements.py`: depends on `require_api_key`, validates body, attempts insert, on `IntegrityError` looks up + returns the existing row; persists `api_key_id`, `client_timestamp`, server-side `server_timestamp` + `created_at` | AI | DONE | |
| 2.4 | Wire the router into `app/main.py` under prefix `/api/v1` with tag `acknowledgements` so it shows in OpenAPI | AI | DONE | |
| 2.5 | Run full backend test suite → must stay green | AI | WIP | Bash classifier outage prevented running `pytest` from this session. All files in place; needs `pytest` run to confirm green. |

---

## Block 3 — Integration handover for the Flex Message team

One-page doc + a `curl` recipe.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 3.1 | Add `docs/integrations/v1/FLEX_MESSAGE_ACK.md` — endpoint URL, headers, request schema, response schema, error codes, sample `curl`, sample LINE Flex Message JSON snippet whose postback handler should call us | AI | DONE | One-page integration guide. |
| 3.2 | Confirm OpenAPI is exposed at `/docs` and `/openapi.json` (FastAPI default) — add a one-liner in the integration doc pointing there | AI | DONE | Pointer added in §1. |

---

## Block 4 — Smoke through ngrok

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 4.1 | Verify locally: `curl -X POST http://localhost:8273/api/v1/acknowledgements -H "X-API-Key: <dev-key>" -d '{...}'` → 201 with `ack_id` | AI | TODO | Uses the dev key from Phase 0 Block 4.8. |
| 4.2 | Verify through ngrok: same call against `https://<ngrok>/api/v1/acknowledgements` → 201 | AI | TODO | |
| 4.3 | Verify idempotent replay returns same `ack_id` | AI | TODO | |

---

## Block 6 — LIFF-authenticated ack path (Phase 1.5)

Adds Pattern A from `FLEX_MESSAGE_ACK.md` so a Flex Message `uri` action can drive an ack without a bot/webhook handler. Spec refs: BRD §4.3.b, Architecture §5.2.b.

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 6.1 | Make `acknowledgements.api_key_id` nullable + migration `0004_acks_api_key_nullable.py` (batch-alter for SQLite) | AI | DONE | Model column flipped to `Optional[int]`; migration uses `batch_alter_table` with `existing_type=Integer`. |
| 6.2 | Real LIFF token verification in `app/core/security.py` — `HybridLIFFVerifier` accepts `?devUserId=` in dev (kept for offline tests) or a real Bearer token verified via `POST https://api.line.me/oauth2/v2.1/verify` against `LIFF_CHANNEL_ID` | AI | DONE | `StubLIFFVerifier` retained for tests that need only the dev-bypass behavior. `get_liff_verifier()` now wires `HybridLIFFVerifier`. |
| 6.3 | **Tests first** — `backend/tests/test_acknowledgements_liff.py`: missing auth → 401; `?devUserId=` in dev → 201; idempotent replay → 200 + same id; body uses `context.{store_id, chat_type, chat_id}` | AI | DONE | 6 cases. Real-token network call still mockable via `app.dependency_overrides[get_liff_verifier]` if needed. |
| 6.4 | Add `POST /api/v1/acknowledgements/liff` to `app/api/v1/acknowledgements.py` — depends on `require_liff_user`, writes ack with `api_key_id=NULL`, `line_user_id` from token | AI | DONE | Mirrors the server-to-server endpoint's idempotency logic. |
| 6.5 | Frontend `/ack` route: new `AckPage.tsx` — on mount calls `liff.init`, reads `storeId`/`buttonId` from URL, calls `liff.getContext()`, POSTs to `/api/v1/acknowledgements/liff`. Renders loading / success / error states. | AI | DONE | Also forwards `?devUserId=` to the backend when present, for offline testing. |
| 6.6 | Frontend test for `/ack` happy path: mocked LIFF + fetch → component reaches "Acknowledged" state with correct POST body | AI | DONE | 2 cases (happy + error). |
| 6.7 | Update `App.tsx` to include `/ack` route | AI | DONE | Fallback nav also gains an "Acknowledge" link. |
| 6.8 | Verify pytest + vitest both green | AI + USER | DONE | 30 backend + 5 frontend tests green after Phase 1.5 work. |
| 6.9 | Smoke test from a real LINE Flex Message on phone | USER | DONE | Confirmed end-to-end on 2026-05-22: tap → AckPage shows "Acknowledged #N" → exactly one row written with real LINE userId (`U073dcd5e78b8f4db7bab98653586104a`-class hash), `api_key_id=NULL`, `context` populated with `store_id`/`chat_type`/`chat_id`. Required a small mountain of incidental fixes — see CHANGELOG. |

---

## Block 5 — Exit gate

| # | Task | Owner | Status | Notes |
|---|---|---|---|---|
| 5.1 | All tests green; `/docs` reachable through ngrok | USER + AI | DONE | 30 backend + 5 frontend tests green; `/docs` reachable via ngrok. |
| 5.2 | Integration doc delivered to flex-message team | USER | TODO | `docs/integrations/v1/FLEX_MESSAGE_ACK.md` ready — Pattern A (URI → LIFF, recommended) + Pattern B (postback). Hand off when convenient; doesn't gate Phase 2. |
| 5.3 | Update `DEVELOPMENT_PLAN.md` — mark Phase 1 complete with a one-line retro | AI | DONE | Retro added at end of Phase 1 section. |
| 5.4 | CHANGELOG entry | AI | DONE | Live in `[Unreleased]`. |
| 5.5 | Sign-off → "Phase 1 done; clear to start Phase 2 (comment form)" | USER | DONE | Confirmed 2026-05-22. |

---

## Phase 1 exit criteria (recap from Plan §Phase 1)

- [ ] Flex Message team can postback to our endpoint and the row lands in the DB.
- [ ] OpenAPI page accessible at the ngrok URL.
- [ ] Negative tests pass: missing key → 401, malformed body → 422, inactive key → 401.

---

## Open decisions / carry-overs

- **LIFF channel-ID mismatch** (from Phase 0): still unresolved. Not blocking — this phase doesn't touch LIFF. Resolve before Phase 2.
- **CI 8.1 verification** (from Phase 0): `npm install` of new eslint deps was blocked by a Bash classifier outage. Retry when classifier is back.
