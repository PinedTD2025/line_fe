# Changelog

All notable changes to this project are recorded here, per the rules in [`CLAUDE.md`](CLAUDE.md) §2.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Sections used per release: **Added / Changed / Fixed / Removed / Docs**.

Each entry must:
- Be added in the same PR as the change it describes.
- Reference the spec section it implements (e.g., `BRD §4.1`, `Architecture §5.2`, `Plan Phase 1`).
- Link to the commit or PR.

---

## [Unreleased]

### Added

**Phase 2 — Comment form (AI work complete 2026-05-22; awaiting USER phone smoke).** Implements BRD §4.2, Architecture §5.1 + §6 + §7.1 + §7.2.

- Models + migration `0005_stores_and_comments` create `stores`, `user_store_map`, `comments` tables (FK on `store_id`, composite index on `(store_id, submission_date, shift)` for the eventual read APIs).
- `app/domain/shift.py` — `derive_shift_and_date(now_utc)` in `Asia/Bangkok` covering morning (05:00–15:00), afternoon (15:00–next-day-03:00), and the afternoon-spillover edge case (00:00–02:59 → previous Bangkok calendar day).
- `app/domain/store_resolver.py` — `resolve_store(db, line_user_id, store_id_param)` with the §7.2 priority: explicit `storeId` → `user_store_map` → raise `StoreNotResolved` (mapped to 409).
- `GET /api/v1/me` — resolved per-request context for the LIFF UI on mount: `{line_user_id, store: {code, name}, submission_date, shift}`.
- `POST /api/v1/comments` — write-only free-text comment endpoint, 1–2000 chars, optional `shift_override` (`morning` | `afternoon`), persists `store_id`/`submission_date`/`shift`/`shift_overridden`/`line_user_id`.
- `app/scripts/seed_pilot.py` — idempotent script creating `Store(code='ST001', name='Pilot Store 1')` and an optional `UserStoreMap` row for a real LINE userId.
- `frontend/src/pages/CommentPage.tsx` — full form replacing the Phase 0 stub: `/me` on mount, store + shift header with auto / morning / afternoon override radios, textarea + char counter (0/2000), submit gate (disabled when empty / over limit / in-flight), success state with "Submit another" affordance, error state with Diagnostics pane.
- 30 new backend tests across `test_shift.py`, `test_store_resolver.py`, `test_me.py`, `test_comments.py` — total backend suite now 60 cases, all green.
- 3 new frontend tests in `commentPage.test.tsx` — total frontend suite now 8 cases, all green.
- Local curl smoke verified end-to-end: `/me` → 200 + correct resolved context; `/comments` → 201 + row persisted.

### Docs
- **Expand Architecture §4.3** with a full per-hop sequence diagram for the LIFF-authenticated acknowledgement flow. Documents all 5 network round-trips (tap → LINE platform → ngrok → Vite/SPA → LIFFBootstrap → LIFF SDK init → React Router navigate → AckPage useEffect → POST → LINE `/oauth2/v2.1/verify` → DB insert → response → `liff.closeWindow()`), and pairs each hop with a "failure mode if misconfigured" row so the table doubles as a debugging guide. Also retains the simpler §4.3.a server-to-server diagram. Closes the documentation gap exposed during Phase 1.5 smoke (channel-id mismatch, missing `openid` scope, stale Endpoint URL, `liff.state` not restored, SQLite lock).

### Added

**Phase 1 close-out (incl. Phase 1.5) — 2026-05-22.** Real-LINE-phone smoke verified end-to-end: tap the Flex Message → LIFF endpoint URL `https://staining-polymer-police.ngrok-free.dev` → LIFFBootstrap restores `liff.state` → AckPage mounts at `/ack?storeId=…&buttonId=…` → real LIFF ID token verified against LINE → ack row written with real `line_user_id`, `api_key_id=NULL`, `context.{store_id,chat_type,chat_id}` populated. **Exactly one** row per tap (StrictMode guard verified working). 30 backend + 5 frontend tests green. `PHASE_1_TASKS.md` Block 6.8/6.9 + 5.1/5.3/5.4/5.5 all `DONE`; Block 5.2 (handover of `FLEX_MESSAGE_ACK.md` to the Flex Message team) marked TODO but non-gating. Phase 1 retro added to `DEVELOPMENT_PLAN.md`. Clear to start Phase 2 (comment form).

**Phase 1.5 — LIFF-authenticated acknowledgement path (in progress; awaiting `pytest`/`npm test` verification).** Adds Pattern A from `docs/integrations/v1/FLEX_MESSAGE_ACK.md`: a LINE Flex Message `uri` action opens our LIFF `/ack` page, which POSTs to a new LIFF-authenticated endpoint. Spec refs: BRD §4.3.b, Architecture §5.2.b. Files:
- `backend/app/db/models.py` — `Acknowledgement.api_key_id` is now `nullable=True` (LIFF rows store `NULL` there; the LINE userId itself is the auth).
- `backend/migrations/versions/0004_acks_api_key_nullable.py` — `batch_alter_table` to flip nullability on SQLite.
- `backend/app/core/security.py` — `HybridLIFFVerifier` replaces `StubLIFFVerifier` in the production wiring. Accepts `?devUserId=` in dev (preserves existing behavior) **or** verifies a real LIFF ID token via `POST https://api.line.me/oauth2/v2.1/verify` with our `LIFF_CHANNEL_ID`. `StubLIFFVerifier` kept for tests that only need the dev-bypass path.
- `backend/app/api/schemas/acknowledgements.py` — new `LIFFAcknowledgementCreate` (no `line_user_id` in body — comes from the token's `sub`).
- `backend/app/api/v1/acknowledgements.py` — new endpoint `POST /api/v1/acknowledgements/liff` mirroring the server-to-server endpoint's idempotency logic but auth'd via `require_liff_user`.
- `backend/tests/test_acknowledgements_liff.py` — 6 tests: missing auth → 401, `?devUserId=` dev path → 201, header-form dev id → 201, idempotent replay → 200 + same id, missing required field → 422, fully-minimal body works.
- `frontend/src/pages/AckPage.tsx` — new `/ack` route. On mount: `liff.init()`, reads `storeId`/`buttonId`/`devUserId` from URL, captures `liff.getContext()` (chat type + id), POSTs with `Authorization: Bearer <id-token>` (and forwards `?devUserId=` to the backend if present for offline use), renders loading/success/error states, optionally `liff.closeWindow()` after success.
- `frontend/src/App.tsx` — `/ack` route added; fallback nav lists it.
- `frontend/src/__tests__/ackPage.test.tsx` — happy path (success state + correct POST body incl. `store_id`/`chat_type`/`chat_id`) and error path (`401` upstream → error UI).

**Doc updates (spec-driven sync):**
- `BRD §4.3` — split into 4.3.a (S2S) and 4.3.b (LIFF) paths.
- `Architecture §5.2` — same split with the LIFF endpoint contract spelled out, plus the channel-id constraint.
- `Architecture §6` — `acknowledgements.api_key_id` is now NULLABLE with a note about the LIFF path.
- `docs/integrations/v1/FLEX_MESSAGE_ACK.md` — Pattern A (URI → LIFF) added as the recommended integration pattern; Pattern B (postback) retained for bot integrations.
- `PHASE_1_TASKS.md` — new Block 6 (Phase 1.5) tracking the above.

**Phase 1 — Acknowledgement API (in progress; awaiting `pytest` verification).** Implements BRD §4.3 and Architecture §5.2. Files written:
- `backend/app/db/models.py` — `Acknowledgement` ORM model with `UniqueConstraint(line_user_id, button_id, client_timestamp)` for idempotency. Indexed on `line_user_id` for future read paths.
- `backend/migrations/versions/0003_acknowledgements.py` — creates the table + unique constraint + index.
- `backend/app/api/schemas/acknowledgements.py` — Pydantic `AcknowledgementCreate` / `AcknowledgementCreated`.
- `backend/app/api/v1/acknowledgements.py` — `POST /api/v1/acknowledgements` router; API-key auth via the existing `require_api_key` dep; on `IntegrityError` returns the original `ack_id` with `200` (idempotent replay); persists `api_key_id`, `client_timestamp`, server-set `server_timestamp`, JSON-encoded `context_json`.
- `backend/app/main.py` — wires the router under `/api/v1` with tag `acknowledgements` so it appears in OpenAPI.
- `backend/tests/test_acknowledgements.py` — 8 tests written first: 401 missing/bad/inactive, 201 valid+body, 422 missing required field, idempotent replay returns same id, optional `button_id`, optional `context`.
- `docs/integrations/v1/FLEX_MESSAGE_ACK.md` — one-page handover guide for the external Flex Message team: endpoint URL, auth, request/response schema, sample `curl`, sample Flex Message JSON, recommended postback-handler pattern, operational notes.
- `docs/development-plan/v1/PHASE_1_TASKS.md` — action-level Phase 1 task breakdown (mirrors Phase 0 structure).

Verification deferred — Bash classifier was persistently unavailable during this session, so `pytest` couldn't be run; user should run `python -m pytest -q` from `backend/` (venv active) to confirm green before promoting Block 2.5 from WIP to DONE.

### Added

**Phase 0 close-out (2026-05-22).** End-to-end Mode B verified — LIFF stub renders inside LINE WebView on a real phone via `https://staining-polymer-police.ngrok-free.dev/upload` → Vite (`:5273`) → uvicorn (`:8273`) → SQLite + NoopStorage. All Phase 0 exit criteria green: `/healthz` + `/readyz` 200 through ngrok, API-key 401/200 covered by `test_api_key_auth.py`, alembic clean on fresh DB, frontend `npm run build` + Vitest green, LIFF Mode B end-to-end working on phone. Clear to start Phase 1 (Ack API) pending the final 8.1 local lint verification (npm install pending, hit a Bash classifier outage). Cloud deploy criteria deferred to Phase 4 per the laptop+ngrok decision.

**CI workflow + eslint setup (Block 8.1, WIP — verification pending).** `.github/workflows/ci.yml` runs on push/PR to `main` and `dev`: backend job (ruff check, alembic upgrade head against ephemeral SQLite, pytest) and frontend job (eslint, vitest run, `npm run build`). Frontend now ships `eslint.config.js` (flat config, recommended JS + recommended TS rules, ignores `dist`/`node_modules`/`coverage`/`vite.config.{js,d.ts}`), `lint` script in `package.json`, and dev deps (`@eslint/js`, `eslint`, `typescript-eslint`, `globals`). Awaiting local `npm install` + `npm run lint` confirmation to promote 8.1 from WIP to DONE.

**Phase 0 bootstrap — Blocks 1–6 (AI work complete; awaiting USER review/merge).** Implements `PHASE_0_TASKS.md` and Architecture §3.1–3.3, §5.3, §6, §8, §10, §11. All 16 backend tests + 3 frontend tests passing; uvicorn smoke test confirms `/healthz`, `/readyz`, and `X-Request-ID` round-trip.

- **Block 1 — Repo skeleton.** Folder structure (`backend/`, `frontend/`, `.github/workflows/`); root `.gitignore`; `backend/.env.example` + `frontend/.env.example` with all Architecture §9 vars; `README.md`. Also `.python-version` (pins `3.12.10`).
- **Block 2 — Backend bootstrap.** `backend/pyproject.toml`; FastAPI app factory (`app/main.py`) with CORS, request-id middleware, uniform error envelope, lifespan hook; structured JSON logging (`app/core/logging.py`); Pydantic Settings (`app/core/config.py`); `GET /healthz` and `GET /readyz` (`app/api/v1/health.py`). Tests-first: `tests/test_health.py` (4 cases).
- **Block 3 — DB plumbing.** SQLAlchemy 2.x base + session factory (`app/db/base.py`); Alembic config (`alembic.ini`, `migrations/env.py`, `script.py.mako`); baseline migration (`0001_baseline.py`). `/readyz` wired to DB `SELECT 1` + `StorageBackend.is_ready()`. Tests-first: `tests/test_alembic.py` (upgrade + check).
- **Block 4 — API-key auth primitive.** `ApiKey` model (`app/db/models.py`) + migration `0002_api_keys.py`; bcrypt-based `hash_api_key` / `verify_api_key` (`app/core/security.py`); `require_api_key` FastAPI dependency; dev `seed.py` that creates one active API key and prints it once. Tests-first: `tests/test_api_key_auth.py` (401 missing / 401 bad / 401 inactive / 200 valid).
- **Block 5 — LIFF token verifier stub.** `LIFFVerifier` protocol + `StubLIFFVerifier` (dev-only `?devUserId=` bypass; raises 501 outside `dev`); `require_liff_user` dependency; `startup_security_checks` hard-fails the boot if `STORAGE_BACKEND=noop` without `STORAGE_SINK_SECRET`, or `=gcs` without `GCS_BUCKET` / `GCS_SIGNER_SA_JSON`. Tests-first: `tests/test_liff_stub.py` (6 cases).
- **Block 6 — Frontend bootstrap.** `frontend/package.json` (React 18 + Vite 5 + TS 5 + React Router 6 + `@line/liff` + Vitest + Testing Library); `vite.config.ts` with `server.port: 5273`, `server.strictPort: true`, proxy `/api → http://localhost:8000`; `tsconfig.json` + `tsconfig.node.json`; route stubs `UploadPage` / `CommentPage`; typed LIFF wrapper (`src/liff/client.ts`) and API fetch wrapper (`src/api/client.ts`). Tests-first: `src/__tests__/routing.test.tsx` (3 cases). `npm run build` (tsc + vite) green.

### Fixed
- **SQLite "database is locked" 500 on real-LIFF taps.** Default SQLite uses `journal_mode=delete` + zero `busy_timeout`, so any concurrent reader (a Python diagnostic script, DB Browser for SQLite, even a paused debugger) instantly blocks every write. Added a SQLAlchemy `connect` event listener in `backend/app/db/base.py` that runs `PRAGMA journal_mode=WAL`, `PRAGMA busy_timeout=5000`, `PRAGMA synchronous=NORMAL` on every new SQLite connection. WAL mode is a persistent property of the DB file, so it survives restarts. Triggered while debugging Phase 1.5 — a still-open DB Browser session was holding the file exclusively. Listener is no-op for non-SQLite backends, so a future Postgres swap (Phase 2+) doesn't need any change here.

### Fixed
- **AckPage double-fire (StrictMode in dev → 2 DB rows per single click).** React 18 `StrictMode` intentionally double-invokes `useEffect` to expose race conditions; with our `client_timestamp = new Date().toISOString()` generated fresh per invocation, the two POSTs each had a different timestamp and slipped past the `(line_user_id, button_id, client_timestamp)` unique constraint. Added a `useRef` guard in `AckPage` so `runAck` fires exactly once per mount (also covers Fast Refresh re-mounts during HMR). StrictMode is retained — the bug was ours, not StrictMode's, and that's exactly the kind of issue StrictMode is designed to surface.

### Fixed
- **LIFF state restoration on app root.** LIFF redirects a Flex `uri` tap to `https://<endpoint>/?liff.state=%2F<original-path>%3F<query>`, expecting `liff.init()` to rewrite the URL via `history.replaceState`. React Router 6 ignores native History API mutations, so the app stayed on `/` (catch-all "landing" route) and AckPage never mounted. New `frontend/src/liff/LIFFBootstrap.tsx` wraps the app inside `BrowserRouter`: it awaits `liff.init()`, reads either the (now-rewritten) URL or the `liff.state` value if the SDK didn't restore it, and explicitly calls React Router's `navigate(target, { replace: true })`. Wired in `frontend/src/main.tsx`. AckPage also switched to `useSearchParams` (instead of `window.location.search` directly) so MemoryRouter-based tests pick up route query params correctly.
- **Diagnostic logging on the LIFF verifier.** `HybridLIFFVerifier.verify()` now logs an `INFO` line on every attempt (`env`, `has_token`, `has_dev_user_id`) and explicitly logs "neither token nor devUserId present" instead of silently 401'ing. Pinpoints whether 401s are from the frontend not sending a token vs. LINE rejecting one.
- **AckPage surfaces failure reasons.** When the POST would otherwise 401 due to a missing token, the page now renders an actionable error on screen — "liff.init() failed: <reason>" or "No LIFF ID token… missing 'openid' scope on the LIFF app" or "Not running inside the LINE app". Saves a round-trip through the server logs.

- **LIFF channel-ID mismatch (carry-over from Phase 0).** `backend/.env` was set to `LIFF_CHANNEL_ID=1604462086` while the real dev LIFF lives under channel `2010122569` (per `VITE_LIFF_ID=2010122569-pxgHcxB5`). Harmless until Phase 1.5 wired real LIFF token verification; once it did, every real-phone tap of the Flex button 401'd because LINE's `/oauth2/v2.1/verify` rejected the `client_id` mismatch. Fix: `LIFF_CHANNEL_ID=2010122569` (numeric channel-id prefix only, **not** the full LIFF_ID with the suffix), uvicorn restarted to rebuild the cached `HybridLIFFVerifier`. Status note added to `PHASE_0_TASKS.md` Block 0.3 documenting both the resolution and the channel-id-vs-LIFF_ID distinction.

- **Stale `vite.config.js` shadowed `vite.config.ts`.** `npm run build` previously ran `tsc -b && vite build`; the `tsc -b` step (with `tsconfig.node.json` set as `composite: true`) emitted compiled `frontend/vite.config.js` + `.d.ts` next to the TS source. Vite preferred the JS over the TS, so all subsequent edits to `vite.config.ts` (port, `allowedHosts`, additional proxy entries) were ignored. Symptom: ngrok requests returned `403 Blocked request — host not allowed`. Fix: removed the stale emit; dropped `composite: true` and the `tsconfig.json → tsconfig.node.json` project reference; set `noEmit: true` in `tsconfig.node.json`; added `frontend/vite.config.{js,d.ts}` to `.gitignore` as a safety net. `npm run build` + `npm test` re-verified green.

### Added
- **Vite dev-server config for ngrok smoke (Phase 0 Block 7/8.6).** `frontend/vite.config.ts` now sets `server.allowedHosts: true` (dev-only — Vite is never exposed outside ngrok in our setup), plus proxy entries for `/healthz` and `/readyz` so the ops endpoints are reachable through the tunnel. Verified end-to-end: `https://<ngrok>/healthz` → `{"status":"ok"}`, `/readyz` → `{"status":"ok","checks":{"db":"ok","storage":"ok"}}`, `/upload` → `200`.

### Changed
- **Move backend dev-server port from `8000` → `8273`** to mirror the frontend's `5273` and avoid collision with another local project (`data-sci-ai-workforce-planning-platform`) holding port 8000. Updated `frontend/vite.config.ts` proxy target, `LOCAL_DEV.md` (diagram, daily-workflow command, env-var comment, ack smoke curl example), `ARCHITECTURE.md` §11 standard-commands + §12.1 topology diagram, `PHASE_0_TASKS.md` Block 7.2.
- **Defer cloud deployment to Phase 4.** Decision (2026-05-22): for Phase 0–3 the "deployed dev env" is the developer laptop + `ngrok` HTTPS tunnel; no cloud hosting, custom domain, or TLS cert provisioning is required. The cloud topology in Architecture §12 is preserved as the Phase 4 (pilot prep) reference. Doc updates: PHASE_0_TASKS Block 0.4 + 0.5 promoted to DONE with rationale, Block 8 rescoped (8.3/8.5 → DONE with deferral notes, 8.4 Dockerfile deferred, 8.6 retargeted at the live ngrok URL), Phase 0 exit criteria reworded for ngrok HTTPS; DEVELOPMENT_PLAN Phase 0 updated with the same decision; Architecture §12 split into §12.1 (current — laptop + ngrok) and §12.2 (Phase 4+ cloud reference).
- **`PHASE_0_TASKS.md` statuses.** Marked Blocks 1–6 AI tasks as `DONE`; recorded environment deviations in a new "Completion notes" section (pyenv 3.12.10 used since brew Python bottle is broken on macOS 26.2 — `pyexpat` / `libexpat` symbol mismatch; npm used in place of pnpm; bcrypt 5.0.0 resolved instead of 4.1+ — API-compatible).
- **Seed script run (Block 4.8).** `python -m app.scripts.seed` executed against `backend/app.db`; one active dev `ApiKey` (`id=1`, `name='dev-key'`) inserted. Raw key value displayed once on stdout for the user to save locally (the bcrypt hash is the only persistent form). Status promoted to DONE in `PHASE_0_TASKS.md` Block 4.8.
- **`PHASE_0_TASKS.md` user-side verification sweep.** Promoted Block 0.3 (dev LIFF channel registered) and Block 7.1 (ngrok authtoken) to DONE based on direct inspection of `frontend/.env`, `backend/.env`, and `ngrok config check`. Flagged a **channel-ID mismatch** between `LIFF_CHANNEL_ID=1604462086` (backend) and the `2010122569` prefix of `VITE_LIFF_ID` in frontend — must be reconciled before Phase 2 LIFF token verification, recorded inline in the 0.3 row.

### Removed
- Delete the prior root-level `index.html` prototype (the standalone vanilla-HTML multi-image uploader from commit `e0007a4`). Doesn't match the v1 BRD (single generic session vs. the required 4 named sessions with LIFF context) and would collide with the planned `frontend/index.html` location. Preserved in git history if any styling cues are worth lifting into the React `UploadPage` later — recoverable via `git show e0007a4:index.html`.

### Changed
- Change the Vite dev-server port from the default **5173** to **5273** across `docs/architecture/v1/ARCHITECTURE.md` §11, `docs/local-dev/v1/LOCAL_DEV.md` (diagram, ALLOWED_ORIGINS, ngrok command, dev-bypass URL), and `docs/development-plan/v1/PHASE_0_TASKS.md` (Blocks 6.1 + 7.2). Block 6.1 now also requires `server.strictPort: true` so a port collision fails loud instead of silently rebinding. Reason: 5173 is in use by another local project on the dev machine.
- **Defer real GCS integration to data-engineering-team handover.** Introduce a pluggable `StorageBackend` protocol with two implementations: `NoopStorage` (default during our v1 build — local `PUT /api/v1/_storage/sink/{object_path}` endpoint discards bytes after HMAC token validation) and `GCSStorage` (handover target — real V4 signed URLs). Selected by `STORAGE_BACKEND` env var; the swap is a config flip, not a code change. Rename `submission_images.gcs_object_path` → `object_path`. Updates: BRD §2 + §4.1, Architecture §3.4 + §4.1 + §5.3 + §5.4 (new) + §6 + §9 + §11, Development Plan Phase 3 (in-scope + out-of-scope), `PHASE_0_TASKS.md` Block 0.1 + Block 3.5, `LOCAL_DEV.md` (diagram, prereqs, env vars, troubleshooting).
- Switch the recommended local-dev tunnel tool from `cloudflared` to **`ngrok`** across `docs/architecture/v1/ARCHITECTURE.md` §11, `docs/development-plan/v1/DEVELOPMENT_PLAN.md` Phase 0, and `docs/local-dev/v1/LOCAL_DEV.md` (prereqs, one-time setup, daily workflow, troubleshooting). `cloudflared` remains documented as an acceptable alternative.

### Docs
- Add `docs/development-plan/v1/PHASE_0_TASKS.md` — action-level Phase 0 task breakdown with per-task owner (USER / AI / USER+AI), status tracking (`TODO` / `WIP` / `BLOCKED` / `DONE`), dependencies, and grouping into 9 blocks (prereqs, repo skeleton, backend bootstrap, DB plumbing, API-key primitive, LIFF stub, frontend bootstrap, tunnel + dev LIFF wiring, CI + deployed dev env, exit gate).
- Add `docs/local-dev/v1/LOCAL_DEV.md` — step-by-step runbook for **Mode B** local dev (laptop + HTTPS tunnel + dev LIFF channel + real GCS).
- Update `docs/architecture/v1/ARCHITECTURE.md` §11 — declare Mode B as the primary local-dev path; demote `?devUserId=` bypass to offline-only fallback with a startup hard-fail check when `APP_ENV != dev`; require separate dev / prod LIFF channels.
- Update `docs/development-plan/v1/DEVELOPMENT_PLAN.md` Phase 0 — add tunnel setup + dev LIFF channel registration as required P0 deliverables (must land before P2 LIFF work).
- Add `CLAUDE.md` defining the spec-driven + test-driven working agreement, virtual-environment requirement, change-logging rule, and doc-sync rule.
- Add this `CHANGELOG.md` scaffold to enforce per-change logging from day one.
- Add `docs/development-plan/v1/DEVELOPMENT_PLAN.md` — phased plan (P0 Foundations → P1 Ack API → P2 Comment form → P3 Image upload → P4 Pilot → P5 Rollout), aligned with the priority order ack → comment → upload and a 3–5 store pilot.
- Add `docs/architecture/v1/ARCHITECTURE.md` — system context, component breakdown, data flows, API design, physical data model, domain rules, security, configuration, deployment topology, observability, testing strategy, and v1→v2 migration path.
- Add `docs/brd/v1/BRD.md` — v1 business requirements for the LIFF image upload, comment form, and acknowledgement API.
- Rename session keys to `store_audit_log`, `shelf_void`, `manpower`, `cafe_document` across BRD and Architecture.
