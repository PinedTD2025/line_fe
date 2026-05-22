# Local Development Runbook

**Version:** 1.0
**Status:** Draft
**Date:** 2026-05-22
**Companions:** [`CLAUDE.md`](../../../CLAUDE.md), [`docs/architecture/v1/ARCHITECTURE.md`](../../architecture/v1/ARCHITECTURE.md) (§11 is authoritative), [`docs/development-plan/v1/DEVELOPMENT_PLAN.md`](../../development-plan/v1/DEVELOPMENT_PLAN.md)

This document is the step-by-step runbook for working on the platform locally. The conceptual model lives in Architecture §11; this file is the procedure.

---

## 1. Mode at a glance

We run **Mode B**: laptop code + HTTPS tunnel + real LINE.

```
   Your phone (LINE app)
        │
        │ https://<random>.ngrok-free.app/upload
        ▼
   ngrok  ◄─── runs on your laptop
        │
        ▼
   Vite dev :5273  ──proxy /api──►  uvicorn :8273  ──►  SQLite (file)
                                          │
                                          └──►  Storage sink  (Noop: discards bytes)
```

- **Storage is `noop`** during our v1 build. The sink endpoint validates an HMAC token and discards the PUT body. No GCS credentials required. Data engineering team flips to real GCS at handover.
- LIFF is **real** — a dev LIFF channel points at the tunnel URL.
- A fallback offline `?devUserId=` bypass exists per Architecture §11 but should not be used unless LINE is unreachable.

---

## 2. Prerequisites (install once)

| Tool | Purpose | Install |
|---|---|---|
| Python 3.11+ | Backend runtime | `brew install python@3.11` (macOS) |
| Node 20+ | Frontend runtime | `brew install node@20` |
| pnpm (or npm) | Frontend deps | `npm i -g pnpm` |
| ngrok | HTTPS tunnel to laptop | `brew install ngrok` (or download from ngrok.com) |
| LINE app on phone | Real LIFF testing | App Store / Play Store |
| LINE Developer account | LIFF channel management | https://developers.line.biz |
| GCS dev bucket + SA JSON | **Not required during v1 build** (storage defaults to `noop`). Deferred handover task for the data engineering team. | — |

**Accounts / artifacts you need to obtain before starting:**
- `LIFF_CHANNEL_ID` and `LIFF_ID` for the **dev** LIFF channel (separate from prod).
- A random `STORAGE_SINK_SECRET` for HMAC-signing noop sink URLs (`openssl rand -hex 32`). Save in `backend/.env`.
- An ngrok account (free is fine) and your personal **authtoken** from https://dashboard.ngrok.com — configured once per machine.
- *(Deferred to handover)* GCS bucket + service-account JSON — only needed when the data engineering team flips `STORAGE_BACKEND=gcs`.

---

## 3. One-time repo setup

> All Python commands run inside the backend venv. Activate before each session: `source backend/.venv/bin/activate`. (CLAUDE.md §1.3.)

```bash
# 1. Clone and enter
git clone <repo-url> line_image_upload
cd line_image_upload

# 2. Backend venv + deps
python3.11 -m venv backend/.venv
source backend/.venv/bin/activate
pip install --upgrade pip
pip install -e "backend[dev]"      # or: uv pip install -e "backend[dev]"

# 3. Backend env
cp backend/.env.example backend/.env
# edit backend/.env — see §4 for required keys

# 4. DB schema + seed
alembic -c backend/alembic.ini upgrade head
python -m app.scripts.seed         # seeds stores, user_store_map, sessions_config, dev api_keys

# 5. Frontend deps
cd frontend
pnpm install
cp .env.example .env
# edit frontend/.env — see §4 for required keys
cd ..

# 6. ngrok authtoken (one-time per machine; grab from https://dashboard.ngrok.com)
ngrok config add-authtoken <YOUR_NGROK_AUTHTOKEN>
```

---

## 4. Environment variables

**`backend/.env`** (see Architecture §9 for full list):

```
APP_ENV=dev
DATABASE_URL=sqlite:///./app.db
LIFF_CHANNEL_ID=<your dev LIFF channel id>
LIFF_VERIFY_MODE=remote

# Storage — default during v1 build is `noop` (bytes discarded by a local sink).
STORAGE_BACKEND=noop
STORAGE_SIGNED_URL_TTL_SECONDS=600
STORAGE_SINK_SECRET=<openssl rand -hex 32>

# GCS vars — leave empty during v1 build; populated by data eng team at handover.
# GCS_BUCKET=
# GCS_SIGNER_SA_JSON=

ALLOWED_ORIGINS=https://<your-tunnel-domain>,http://localhost:5273
LOG_LEVEL=DEBUG
```

**`frontend/.env`**:

```
VITE_LIFF_ID=<your dev LIFF id>
VITE_API_BASE_URL=/api    # vite proxies /api → :8273
```

---

## 5. Daily workflow (run every session)

Open three terminals.

**Terminal A — backend:**
```bash
cd line_image_upload
source backend/.venv/bin/activate
# sanity check — must print a path inside backend/.venv
which python
uvicorn app.main:app --reload --port 8273 --app-dir backend
```

**Terminal B — frontend:**
```bash
cd line_image_upload/frontend
pnpm dev
# Vite serves at http://localhost:5273 and proxies /api → :8273
```

**Terminal C — tunnel:**
```bash
ngrok http 5273
# Note the printed Forwarding URL, e.g. https://1a2b-3c4d.ngrok-free.app
```

**LINE Developer console (when tunnel URL changes):**
1. Open the **dev** LIFF app (not prod).
2. Set **Endpoint URL** to the tunnel URL plus the route you want to land on, e.g. `https://1a2b-3c4d.ngrok-free.app/upload`.
3. Save.

**On your phone:**
1. Send yourself the LIFF link: `https://liff.line.me/<dev VITE_LIFF_ID>?storeId=ST001`
2. Tap it in LINE → opens inside LINE's WebView → hits your laptop.
3. Watch Terminal A for backend logs.

> Tip: with a paid ngrok plan you can reserve a **static domain** (e.g. `your-name.ngrok.app`) and start it with `ngrok http --domain=your-name.ngrok.app 5273`. The URL stops changing every restart and you don't need to update the LIFF Endpoint each time. Useful local-inspector: open `http://127.0.0.1:4040` while ngrok is running to see every request hitting your laptop.

---

## 6. Running tests (CLAUDE.md §1.2 — tests first)

```bash
# Backend (venv active)
pytest backend/tests
# Frontend
cd frontend && pnpm test
```

Both must pass before any PR is opened. CI runs the same commands.

---

## 7. Smoke-testing the ack endpoint without LINE

The acknowledgement endpoint is server-to-server, no LIFF needed:

```bash
curl -X POST http://localhost:8273/api/v1/acknowledgements \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <dev-api-key-from-seed>" \
  -d '{
    "line_user_id": "Utestuser1234",
    "button_id": "ack_promo_2026_05",
    "context": {"campaign": "may"},
    "client_timestamp": "2026-05-22T10:15:00+07:00"
  }'
```

Expected: `201 { "ack_id": ... }`. The same call works against the deployed dev env, or from the LINE Flex Message Simulator's postback configuration.

---

## 8. Fallback: dev-bypass for offline work

Only use when LINE is unreachable.

- Set `APP_ENV=dev` (already the default in dev).
- Open the frontend directly at `http://localhost:5273/comment?devUserId=Utestuser1234&storeId=ST001`.
- The backend accepts `devUserId` in place of a verified LIFF ID token **only when `APP_ENV=dev`**. A startup check hard-fails the app if this bypass code path is reachable while `APP_ENV != dev`.

Do not use this bypass to skip writing real LIFF tests — the real path is what ships.

---

## 9. Common issues

| Symptom | Likely cause | Fix |
|---|---|---|
| `liff.init` fails inside LINE | LIFF Endpoint URL doesn't match the tunnel URL exactly, or isn't HTTPS | Update the dev LIFF Endpoint URL to the current tunnel URL |
| CORS error in browser console | Tunnel origin not in `ALLOWED_ORIGINS` | Add it to `backend/.env` and restart uvicorn |
| `STORE_NOT_RESOLVED` (409) | `storeId` not in URL and LINE user not in `user_store_map` | Pass `?storeId=ST001` in the LIFF URL, or seed the mapping |
| Tunnel URL changes every run | ngrok free tier rotates the URL each session | Use a paid ngrok plan + reserved static domain, or update the LIFF Endpoint URL each restart |
| ngrok `ERR_NGROK_4018` or "authtoken required" | Authtoken not configured on this machine | Run `ngrok config add-authtoken <token>` (one-time per machine) |
| Backend can't sign GCS URLs *(only when `STORAGE_BACKEND=gcs`)* | `GCS_SIGNER_SA_JSON` path wrong or SA lacks `objectCreator` | Verify the path and IAM role |
| Sink endpoint returns 401 *(when `STORAGE_BACKEND=noop`)* | HMAC token expired or `STORAGE_SINK_SECRET` mismatched between issuer and verifier | Regenerate token by re-requesting the upload URL; ensure both backend processes share the same `STORAGE_SINK_SECRET` |
| `which python` shows system Python | Venv not activated | `source backend/.venv/bin/activate` (CLAUDE.md §1.3) |
| Through ngrok: `403 Blocked request — host not allowed` | Vite's DNS-rebinding guard is rejecting the ngrok Host header | `vite.config.ts` must set `server.allowedHosts: true` (dev-only — Vite is not publicly exposed outside ngrok). Restart Vite after changing. |
| ngrok `/healthz` or `/readyz` returns the React app's HTML instead of JSON | These ops endpoints live at the backend root, not under `/api` | `vite.config.ts` must include explicit proxy entries for `/healthz` and `/readyz`, both pointing at `http://localhost:8273` |
| Edits to `vite.config.ts` appear to have no effect | A stale `vite.config.js` (left by `tsc -b`) is being preferred by Node's module loader | Delete `frontend/vite.config.js` and `frontend/vite.config.d.ts` (both `.gitignore`d). Root cause was fixed in commit history: `tsconfig.node.json` no longer emits — keep `noEmit: true` there. |

---

## 10. What this runbook does *not* cover

- **Production deployment** — covered in Architecture §12.
- **Provisioning the GCS bucket / dev SA / LIFF channels** — owned by ops; out of scope here.
- **CI configuration** — covered in Development Plan Phase 0.
