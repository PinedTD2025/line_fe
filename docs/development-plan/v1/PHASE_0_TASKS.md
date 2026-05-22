# Phase 0 — Foundations: Action-Level Task Breakdown

**Version:** 1.0
**Status:** Blocks 1–6 AI work complete; awaiting USER review/merge + Blocks 7–9
**Date:** 2026-05-22
**Parent:** [`docs/development-plan/v1/DEVELOPMENT_PLAN.md`](DEVELOPMENT_PLAN.md) (Phase 0 §)
**Governs:** All Phase 0 work. Tasks here implement Plan §Phase 0 line-by-line.

This document tracks **every action** required to complete Phase 0. Update the **Status** column as work progresses. Per [`CLAUDE.md`](../../../CLAUDE.md) §2, every code task also produces a `CHANGELOG.md` entry in the same PR.

---

## How to use this doc

**Owner column:**
- **USER** — Pined performs the action (account setup, decisions, system installs, infra provisioning, PR review/merge, manual verifications).
- **AI** — Claude implements (code, tests, doc updates, CI configs) and produces a PR for the user to review.
- **USER + AI** — collaborative; AI proposes, user executes externally (e.g., LINE console config).

**Status values:** `TODO` · `WIP` · `BLOCKED` · `DONE`

**Per-task rule (CLAUDE.md):** AI tasks always follow **tests first → implement → docs+changelog updated in same PR**. User reviews and merges.

**Block ordering:** generally sequential, but Block 0 (prereqs) and Blocks 1–6 (code scaffolds) can overlap. Block 7 needs Block 6 done. Block 8 needs all code blocks done.

---

## Block 0 — Prerequisites (USER, mostly parallel to AI coding)

These give AI work the inputs it needs. Some may already be done from earlier conversations — mark `DONE` if so.

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 0.1 | **(Deferred)** GCS dev bucket + service-account JSON — **not required during our v1 build**. `STORAGE_BACKEND=noop` is the default. This becomes a handover task for the data engineering team. Generate a random `STORAGE_SINK_SECRET` for `backend/.env` instead (e.g. `openssl rand -hex 32`). | USER | DONE | — | Secret generated and placed in `backend/.env` during AI bootstrap. |
| 0.2 | Sign up for ngrok (free tier OK); copy personal **authtoken** from dashboard.ngrok.com | USER | DONE | — | Required once per machine before Block 7. |
| 0.3 | Register a **dev** LIFF channel in LINE Developer console (separate from prod); record `LIFF_CHANNEL_ID` and `LIFF_ID` | USER | DONE | — | `LIFF_CHANNEL_ID=2010122569` in `backend/.env`; `VITE_LIFF_ID=2010122569-pxgHcxB5` in `frontend/.env`. Channel-id mismatch resolved 2026-05-22 (was previously `1604462086` server-side, causing 401 wrong-`aud` on real LIFF tokens — surfaced once Phase 1.5 wired real verification). **Reminder:** `LIFF_CHANNEL_ID` is only the numeric prefix — never the full `<channel>-<suffix>` LIFF_ID. |
| 0.4 | Confirm deployed-dev hosting target (Cloud Run / GCE / VPS / other) | USER | DONE | — | **Decision (2026-05-22):** for Phase 0 the "deployed dev env" is the developer laptop + `ngrok`. Cloud hosting is deferred until Phase 4 (pilot prep). Block 8 rescoped accordingly. |
| 0.5 | Provision public domain + HTTPS cert for the deployed dev env (or confirm reserved) | USER | DONE | 0.4 | N/A for Phase 0 — `ngrok` provides HTTPS automatically (rotating subdomain on free tier; static domain on paid). Real domain + cert revisited at Phase 4. |
| 0.6 | Install dev-machine tools: Python 3.11+, Node 20+, pnpm, ngrok | USER | DONE | — | Python via pyenv 3.12.10 (brew bottle broken — see Completion notes); Node 26 + npm 11 already present. pnpm not installed → npm used (LOCAL_DEV lists this as acceptable). ngrok still pending USER for Block 7. |

---

## Block 1 — Repo skeleton (AI builds, USER reviews/merges)

Implements Architecture §10 layout. No application code yet.

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 1.1 | Create directory structure: `backend/`, `frontend/`, `.github/workflows/` | AI | DONE | — | |
| 1.2 | Add root `.gitignore` covering `*/.venv`, `__pycache__`, `*.db`, `node_modules`, `dist`, `.env`, `*.env.local` | AI | DONE | 1.1 | |
| 1.3 | Add `backend/.env.example` with every var from Architecture §9 (no real secrets) | AI | DONE | 1.1 | |
| 1.4 | Add `frontend/.env.example` (`VITE_LIFF_ID`, `VITE_API_BASE_URL`) | AI | DONE | 1.1 | |
| 1.5 | Add `README.md` at repo root with one-paragraph project summary + pointer to `docs/local-dev/v1/LOCAL_DEV.md` | AI | DONE | 1.1 | |
| 1.6 | PR review + merge | USER | TODO | 1.1–1.5 | |

---

## Block 2 — Backend bootstrap (AI, tests first)

Skeleton FastAPI app + `/healthz` + `/readyz`. No DB, no auth yet.

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 2.1 | Add `backend/pyproject.toml` — deps: `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `sqlalchemy>=2`, `alembic`, `python-multipart`, `structlog` (or stdlib JSON). Dev deps: `pytest`, `pytest-asyncio`, `httpx`, `ruff`. | AI | DONE | 1.6 | structlog dropped (stdlib JSON used). |
| 2.2 | Create venv + install: `python3.11 -m venv backend/.venv && source backend/.venv/bin/activate && pip install -e "backend[dev]"`. Verify `which python` is inside `backend/.venv/bin/` (CLAUDE.md §1.3) | USER | DONE | 2.1 | AI executed; venv built with `pyenv prefix 3.12.10`. `which python` confirmed inside `backend/.venv/bin/`. bcrypt 5.0.0 resolved (API-compat with spec ≥4.1). |
| 2.3 | Add `backend/app/core/config.py` — Pydantic Settings reading `backend/.env`, fields per Architecture §9 | AI | DONE | 2.2 | |
| 2.4 | Add `backend/app/core/logging.py` — structured JSON logger with `request_id` support | AI | DONE | 2.2 | |
| 2.5 | Add `backend/app/main.py` — FastAPI app factory, CORS middleware (origins from settings), request-id middleware, uniform error envelope | AI | DONE | 2.3, 2.4 | |
| 2.6 | **Tests first:** `backend/tests/test_health.py` — `GET /healthz` returns 200 `{"status":"ok"}`; `GET /readyz` returns 200 once DB ping is wired (initially failing — that's OK, will pass after 3.x). | AI | DONE | 2.5 | 4 tests covering healthz, readyz, request-id round-trip + generation. |
| 2.7 | Implement `/healthz` so the test passes | AI | DONE | 2.6 | |
| 2.8 | PR review + merge (backend skeleton + healthz) | USER | TODO | 2.6, 2.7 | |

---

## Block 3 — DB plumbing (AI, tests first)

SQLAlchemy 2.x + Alembic + baseline migration. Unblocks `/readyz` and Block 4.

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 3.1 | Add `backend/app/db/base.py` — SQLAlchemy 2.x declarative `Base`, sync `SessionLocal`, `engine` from `DATABASE_URL` | AI | DONE | 2.8 | |
| 3.2 | Configure Alembic: `backend/alembic.ini` + `backend/migrations/env.py` reading `DATABASE_URL` from settings | AI | DONE | 3.1 | `env.py` reads via `app.core.config.get_settings()` so it picks up `.env` automatically. |
| 3.3 | Add baseline empty migration (`0001_baseline.py`) | AI | DONE | 3.2 | |
| 3.4 | **Tests first:** `backend/tests/test_alembic.py` — `alembic upgrade head` against a fresh SQLite returns exit 0; `alembic check` passes | AI | DONE | 3.3 | |
| 3.5 | Wire `/readyz` to perform a `SELECT 1` against DB + ask the configured `StorageBackend` for `is_ready()` (Noop always ready; GCS verifies SA JSON path exists and parses). | AI | DONE | 3.1 | Verified live: `/readyz` returns `{"status":"ok","checks":{"db":"ok","storage":"ok"}}`. Architecture §3.4, §5.3. |
| 3.6 | PR review + merge (DB plumbing) | USER | TODO | 3.4, 3.5 | |

---

## Block 4 — API-key auth primitive (AI, tests first)

Generic primitive used by `/api/v1/acknowledgements` in P1. Establishes the pattern.

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 4.1 | Add `ApiKey` model to `backend/app/db/models.py` (id, name, key_hash, active, created_at) | AI | DONE | 3.6 | |
| 4.2 | Add Alembic migration `0002_api_keys.py` | AI | DONE | 4.1 | |
| 4.3 | Add `backend/app/core/security.py` — `hash_api_key`, `verify_api_key` using `bcrypt` (add to `pyproject.toml`) | AI | DONE | 4.1 | bcrypt default. |
| 4.4 | Add `require_api_key` FastAPI dependency (reads `X-API-Key` header, looks up active key, attaches `api_key_id` to request) | AI | DONE | 4.3 | |
| 4.5 | **Tests first:** `backend/tests/test_api_key_auth.py` against a throwaway test-only protected route: missing header → 401, bad key → 401, inactive key → 401, valid active key → 200 | AI | DONE | 4.4 | All 4 cases green. |
| 4.6 | Add `backend/app/scripts/seed.py` — creates one dev `ApiKey`, prints the raw key **once** to stdout | AI | DONE | 4.4 | |
| 4.7 | PR review + merge (API-key primitive) | USER | TODO | 4.5, 4.6 | |
| 4.8 | Run `python -m app.scripts.seed` (venv active); save the printed dev API key in your secure notes | USER | DONE | 4.7 | Executed 2026-05-22. Created `ApiKey id=1, name='dev-key', active=True`. Raw key shown once on stdout — user must persist it locally; the hash (`$2b$12$...`) is what's stored. |

---

## Block 5 — LIFF token verifier stub (AI, tests first)

Stub interface only. Real verification ships in Phase 2 with the comment form.

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 5.1 | Define `LIFFVerifier` protocol in `backend/app/core/security.py` (`verify(token) -> LIFFUser`) | AI | DONE | 4.7 | |
| 5.2 | Implement `StubLIFFVerifier` — accepts `devUserId` query/header when `APP_ENV=dev`; raises 401 otherwise | AI | DONE | 5.1 | Per Architecture §11 fallback. |
| 5.3 | Add `require_liff_user` FastAPI dependency | AI | DONE | 5.2 | Accepts `?devUserId=` or `X-Dev-User-Id` header. |
| 5.4 | Add startup hard-fail check: app refuses to boot if `APP_ENV != dev` and a dev-bypass code path is reachable (e.g., env flag accidentally set) | AI | DONE | 5.2 | Also hard-fails on noop without secret / gcs without bucket / gcs without SA path. |
| 5.5 | **Tests first:** `backend/tests/test_liff_stub.py` — dev mode accepts `devUserId`, non-dev mode rejects, startup check raises on bad combo | AI | DONE | 5.3, 5.4 | 6 tests; all green. |
| 5.6 | PR review + merge (LIFF stub) | USER | TODO | 5.5 | |

---

## Block 6 — Frontend bootstrap (AI, tests first)

Vite + React + TS skeleton with empty page stubs.

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 6.1 | Add `frontend/package.json`, `vite.config.ts`, `tsconfig.json`, `index.html` for React + TS + Vite. **`vite.config.ts` must set `server.port: 5273` and `server.strictPort: true`** so the dev server fails fast if 5273 is taken instead of silently rolling to another port. | AI | DONE | 1.6 | Vite proxy `/api → http://localhost:8273`. Port 5273 chosen to avoid collision with another local project on 5173. Also added `tsconfig.node.json` and `src/vite-env.d.ts`. |
| 6.2 | Add dev deps: `react`, `react-dom`, `react-router-dom`, `@line/liff`, `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `eslint`, `prettier`, `typescript` | AI | DONE | 6.1 | eslint + prettier deferred to Block 8.1 (CI). |
| 6.3 | Run `pnpm install` (first time) | USER | DONE | 6.2 | AI ran `npm install` (pnpm not on machine; npm is the documented alternative). 240 packages installed. |
| 6.4 | Add `frontend/src/main.tsx`, `App.tsx` with router; routes `/upload` and `/comment` | AI | DONE | 6.3 | |
| 6.5 | Add `frontend/src/pages/UploadPage.tsx` and `CommentPage.tsx` — minimal stubs that render their title | AI | DONE | 6.4 | |
| 6.6 | Add `frontend/src/liff/client.ts` — typed wrapper (not initialized; just types and a `getLIFF()` stub for now) | AI | DONE | 6.4 | Real init in P2. |
| 6.7 | Add `frontend/src/api/client.ts` — fetch wrapper that injects auth header (placeholder until P2) | AI | DONE | 6.4 | |
| 6.8 | **Tests first:** `frontend/src/__tests__/routing.test.tsx` — `/upload` renders UploadPage stub, `/comment` renders CommentPage stub | AI | DONE | 6.5 | 3 tests; all green. `npm run build` (tsc + vite) also green. |
| 6.9 | PR review + merge (frontend skeleton) | USER | TODO | 6.8 | |

---

## Block 7 — Local tunnel + dev LIFF wiring (USER + AI)

Proves end-to-end Mode B works before any LIFF code lands.

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 7.1 | `ngrok config add-authtoken <YOUR_NGROK_AUTHTOKEN>` (once per machine) | USER | DONE | 0.2, 0.6 | Verified — `ngrok config check` reports a valid config at `~/Library/Application Support/ngrok/ngrok.yml`. ngrok 3.39.3. |
| 7.2 | Run all three locally: Terminal A `uvicorn app.main:app --reload --port 8273 --app-dir backend`; Terminal B `npm run dev` (in `frontend/`); Terminal C `ngrok http 5273` | USER | DONE | 2.8, 6.9, 7.1 | AI started all three in the background. Backend on `:8273` (healthz/readyz 200); Vite on `:5273` (proxies `/api`, `/healthz`, `/readyz` to backend); ngrok URL: `https://staining-polymer-police.ngrok-free.dev`. |
| 7.3 | Confirm tunnel HTTPS URL serves the frontend stub (open in laptop browser first) | USER | DONE | 7.2 | `curl` through ngrok: `/upload` → 200 HTML, `/healthz` → 200 `{"status":"ok"}`, `/readyz` → 200 `{"status":"ok","checks":{"db":"ok","storage":"ok"}}`. Required fix along the way — see CHANGELOG "Stale vite.config.js" entry. |
| 7.4 | In LINE Developer console: set dev LIFF Endpoint URL to `https://<ngrok-url>/upload`; save | USER | TODO | 0.3, 7.3 | Set Endpoint URL = `https://staining-polymer-police.ngrok-free.dev/upload` on LIFF app `2010122569-pxgHcxB5`. |
| 7.5 | On phone, open `https://liff.line.me/<dev LIFF_ID>?storeId=ST001`; confirm Upload stub renders inside LINE WebView | USER | DONE | 7.4 | Confirmed 2026-05-22: Upload stub ("Phase 3 will replace this stub…") rendered inside LINE WebView on phone. |
| 7.6 | If anything differed from the runbook, update `docs/local-dev/v1/LOCAL_DEV.md` accordingly | AI | DONE | 7.5 | Two deltas folded into LOCAL_DEV: `vite.config.ts` requires `server.allowedHosts: true` + proxy entries for `/healthz` and `/readyz`; added the stale `vite.config.js` shadowing gotcha to the troubleshooting table. |

---

## Block 8 — CI + "deployed" dev environment (ngrok-based for Phase 0)

Lands last in Phase 0 so the codebase is already healthy. Per 0.4 decision, the **"deployed dev env" for Phase 0 is laptop + ngrok**; cloud hosting is deferred to Phase 4 (pilot prep).

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 8.1 | Add `.github/workflows/ci.yml` — jobs: backend `ruff check` + `pytest` + `alembic upgrade head` (sqlite); frontend `eslint` + `vitest run` + `npm run build` | AI | WIP | 5.6, 6.9 | Workflow file written; eslint flat config + deps (`@eslint/js`, `eslint`, `typescript-eslint`, `globals`) added to `frontend/package.json`. **Local verification still pending** — `npm install` + `npm run lint` not yet executed due to a Bash classifier outage during the work. Flip to DONE once those pass locally. |
| 8.2 | (Optional) Configure GitHub branch protection requiring CI to pass | USER | TODO | 8.1 | Needs repo admin; only meaningful after a `git push` exists. |
| 8.3 | ~~Provision cloud dev environment~~ → **Deferred to Phase 4 (pilot prep).** For Phase 0, the host is local + ngrok (covered by Block 7). | USER | DONE | 0.4 | No cloud provisioning needed yet. |
| 8.4 | ~~Add `backend/Dockerfile`~~ → **Deferred to Phase 4** along with cloud hosting. Local dev runs `uvicorn` natively. | AI | TODO | 8.3 | Re-evaluated when cloud target is picked. Stub kept here as a forward marker. |
| 8.5 | ~~First deploy to cloud~~ → **Deferred to Phase 4.** | USER | DONE | 8.4 | N/A for Phase 0. |
| 8.6 | Verify `https://<ngrok-url>/healthz` and `/readyz` both return 200 over HTTPS through the ngrok tunnel (replaces the original "deployed dev domain" criterion). | USER | DONE | 7.3 | Verified: `https://staining-polymer-police.ngrok-free.dev/healthz` → 200 `{"status":"ok"}`; `/readyz` → 200 `{"status":"ok","checks":{"db":"ok","storage":"ok"}}`. |

---

## Block 9 — Phase 0 exit gate

| # | Task | Owner | Status | Depends | Notes |
|---|---|---|---|---|---|
| 9.1 | Verify Plan §Phase 0 exit criteria: `/healthz` + `/readyz` 200 over HTTPS via ngrok; API-key throwaway returns 401/200 correctly; `alembic upgrade` clean on fresh DB; frontend builds & serves; ngrok+dev LIFF flow works on phone | USER | DONE | 7.5, 8.6 | All five criteria verified. `/healthz` + `/readyz` 200 through ngrok ✓; API-key 401/200 covered by `test_api_key_auth.py` ✓; alembic clean on fresh DB ✓; `npm run build` + Vitest green ✓; LIFF stub rendered on phone in LINE WebView ✓. |
| 9.2 | Update `docs/development-plan/v1/DEVELOPMENT_PLAN.md` — mark Phase 0 complete; capture deltas/lessons in a short "Phase 0 retro" footnote | AI | DONE | 9.1 | Retro footnote added at the end of the Phase 0 section. |
| 9.3 | Add `CHANGELOG.md` entry summarizing Phase 0 close-out and what's ready for Phase 1 | AI | DONE | 9.1 | See CHANGELOG.md `[Unreleased]` section. |
| 9.4 | Sign-off — "Phase 0 done; clear to start Phase 1 (Ack API)" | USER | TODO | 9.2, 9.3 | Pending only the 8.1 lint local verification (npm install hit a Bash-classifier outage; retry to flip 8.1 to DONE). |

---

## Phase 0 exit criteria (recap from Plan §Phase 0)

- [x] `GET /healthz` and `GET /readyz` return 200 ~~in the deployed dev environment over HTTPS~~ **locally** (ngrok HTTPS verification pending Block 7/8.6).
- [x] A throwaway `POST` route gated by API-key dependency returns 401 without a key and 200 with a valid one.
- [x] `alembic upgrade head` runs clean on a fresh DB.
- [x] Frontend builds and serves; route stubs render. *(Local — `npm run build` + Vitest both green.)*
- [ ] Mode B end-to-end (ngrok + dev LIFF + phone) works for at least one user.
- [ ] CI green on GitHub.
- [ ] HTTPS reachable via ngrok tunnel (Block 8.6).
- ~~HTTPS deploy reachable on cloud domain~~ → **deferred to Phase 4** (pilot prep).

---

## Completion notes (AI bootstrap, 2026-05-22)

**Environment deviations:**
- **Python:** Spec said `python3.11+`, machine had a broken brew bottle (`python@3.12` and `@3.13` both fail with `pyexpat` / `libexpat` symbol-not-found on macOS 26.2). Workaround: used `pyenv prefix 3.12.10`. The `.python-version` file at repo root pins this.
- **Node/pnpm:** Node 26 + npm 11 already present; pnpm not installed. Used `npm` (LOCAL_DEV §2 lists it as an acceptable alternative). All `pnpm` references in runbooks remain valid as long as the user prefers — the package scripts work with either.
- **bcrypt:** Resolved to `5.0.0` (newer than spec's `>=4.1`). API used (`hashpw`, `checkpw`, `gensalt`) is identical across the major version bump.

**Test coverage:**
- Backend — **16 tests** passing across 4 files (`test_health.py`, `test_alembic.py`, `test_api_key_auth.py`, `test_liff_stub.py`).
- Frontend — **3 tests** passing (`routing.test.tsx`).

**Live smoke test (local uvicorn on :8001):**
- `GET /healthz` → `200 {"status":"ok"}`
- `GET /readyz` → `200 {"status":"ok","checks":{"db":"ok","storage":"ok"}}`
- `X-Request-ID` round-trips correctly.

**Files created (29 files of code + config; doc updates in CHANGELOG):**
- Backend app: `app/{__init__,main}.py`, `app/core/{config,logging,security}.py`, `app/api/v1/health.py`, `app/db/{base,models}.py`, `app/services/storage.py`, `app/scripts/seed.py`
- Backend infra: `pyproject.toml`, `alembic.ini`, `migrations/{env.py,script.py.mako}`, `migrations/versions/{0001_baseline,0002_api_keys}.py`, `.env` (gitignored), `.env.example`
- Backend tests: `conftest.py`, `test_health.py`, `test_alembic.py`, `test_api_key_auth.py`, `test_liff_stub.py`
- Frontend: `package.json`, `vite.config.ts`, `tsconfig.json`, `tsconfig.node.json`, `index.html`, `src/{main.tsx,App.tsx,setupTests.ts,vite-env.d.ts}`, `src/pages/{UploadPage,CommentPage}.tsx`, `src/{liff,api}/client.ts`, `src/__tests__/routing.test.tsx`, `.env.example`
- Root: `.gitignore`, `.python-version`, `README.md`

**Nothing committed.** Per CLAUDE.md §8, commits only happen when the USER asks. All changes are staged-or-untracked in the working tree; user can `git add` / commit as PRs.

---

## Quick-glance summary

| Block | Owner mix | Goal | Spec ref | Status |
|---|---|---|---|---|
| 0 Prereqs | USER | External setup (accounts, infra) | Plan P0 | Mixed — tools done; LIFF/ngrok/deploy pending |
| 1 Repo skeleton | AI → USER review | Folders, gitignore, env templates | Architecture §10 | AI DONE; review pending |
| 2 Backend bootstrap | AI → USER review | FastAPI app + healthz | Architecture §3.2 | AI DONE; review pending |
| 3 DB plumbing | AI → USER review | SQLAlchemy + Alembic baseline | Architecture §3.3, §6 | AI DONE; review pending |
| 4 API-key primitive | AI → USER review + run seed | Reusable auth dep | Architecture §3.2, §6 (api_keys), §8 | AI DONE; review + seed-run pending |
| 5 LIFF stub | AI → USER review | Verifier interface + dev bypass guard | Architecture §11 | AI DONE; review pending |
| 6 Frontend bootstrap | AI → USER review | Vite + React + TS scaffold | Architecture §3.1, §10 | AI DONE; review pending |
| 7 Tunnel + dev LIFF | USER + AI | Mode B end-to-end smoke | Architecture §11, LOCAL_DEV | TODO |
| 8 CI + deployed dev | AI + USER | Continuous checks + first deploy | Plan P0 exit | TODO |
| 9 Exit gate | USER + AI | Sign-off + doc updates | Plan P0 | TODO |
