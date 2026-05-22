# Architecture Design — LINE Image Upload & Submission Platform

**Version:** 1.0
**Status:** Draft
**Date:** 2026-05-22
**Companion to:** [`docs/brd/v1/BRD.md`](../../brd/v1/BRD.md)

---

## 1. Overview

This document describes the technical architecture for v1 of the LINE Image Upload & Submission Platform. It translates the business requirements into concrete components, data flows, APIs, data models, and operational concerns.

**Design principles for v1:**
- **Keep the application stateless for image bytes.** The browser uploads directly to GCS; the backend only signs requests and stores metadata.
- **Single backend service.** No microservices in v1. Modular code organized by domain inside one FastAPI app.
- **Portable schema.** SQLite for MVP, but the schema and ORM choices must allow a Postgres switch without code rewrites.
- **Boundary-only validation.** Validate at HTTP edge (request schemas) and at trust boundaries (LIFF token, API key); trust internal calls.
- **Configuration over code where cheap.** Sessions seeded in DB even though "fixed" in v1, to ease later configurability.

---

## 2. System Context

```
                   ┌───────────────────────────────┐
                   │         LINE App              │
                   │  ┌─────────────────────────┐  │
                   │  │   LIFF WebView          │  │
                   │  │  (React + Vite SPA)     │  │
                   │  └────────────┬────────────┘  │
                   └───────────────┼───────────────┘
                                   │ HTTPS (LIFF ID token)
                                   ▼
        ┌───────────────────────────────────────────────┐
        │           FastAPI Backend Service             │
        │   ┌─────────────┐  ┌──────────────────────┐   │
        │   │  HTTP API   │  │  Domain modules      │   │
        │   │  (routers)  │──│  uploads / comments  │   │
        │   │             │  │  / acks / stores     │   │
        │   └──────┬──────┘  └──────────┬───────────┘   │
        │          │                    │               │
        │          ▼                    ▼               │
        │   ┌─────────────┐     ┌──────────────┐        │
        │   │ LIFF verify │     │ SQLite (MVP) │        │
        │   │ API-key chk │     │  → Postgres  │        │
        │   └─────────────┘     └──────────────┘        │
        └──────┬───────────────────────┬────────────────┘
               │                       │
               │ signed-URL issue      │ (no image bytes)
               ▼                       │
        ┌─────────────────────────────────┐
        │       Google Cloud Storage      │
        │     (bucket owned by other      │
        │      project's lifecycle)       │
        └─────────────────────────────────┘
               ▲
               │ direct PUT (signed URL)
               │
        (back to browser)

        ┌──────────────────────────┐
        │  External Button System  │  ── POST /api/v1/acknowledgements
        │  (server-to-server)      │      (X-API-Key)
        └──────────────────────────┘
```

**Trust boundaries:**
- **Browser ↔ Backend:** LIFF ID token verified server-side on every request.
- **Backend ↔ GCS:** Service-account credentials, never exposed to the browser. Browser receives only short-lived signed URLs.
- **External system ↔ Backend (ack endpoint):** API key in `X-API-Key` header.

---

## 3. Component Breakdown

### 3.1 Frontend (LIFF SPA)

- **Framework:** React 18 + Vite + TypeScript.
- **Routing:** `react-router` with two main routes:
  - `/upload` — image upload page (4 sessions).
  - `/comment` — free-text comment form.
- **State:** Lightweight (React Query for server state, local component state for forms). No Redux in v1.
- **LIFF integration:** Official `@line/liff` SDK. On mount, `liff.init()` then `liff.getIDToken()` and `liff.getProfile()`.
- **Upload mechanism:** Browser obtains a signed URL from backend and performs `PUT` directly to GCS. No multipart through our server.
- **Build target:** Static assets, served either by FastAPI (StaticFiles) or a separate static host. v1 default: served by FastAPI to keep deployment to a single container.

### 3.2 Backend (FastAPI service)

- **Language/runtime:** Python 3.11+, FastAPI, served by `uvicorn` (single worker is fine for MVP; scale via worker count later).
- **Layered structure:**
  - `api/` — HTTP routers, request/response schemas (Pydantic).
  - `domain/` — pure business logic (shift derivation, store mapping, session rules).
  - `services/` — orchestration (GCS signer, submission lifecycle).
  - `repositories/` — DB access (SQLAlchemy 2.x).
  - `core/` — config, security (LIFF verify, API key), logging.
- **ORM:** SQLAlchemy 2.x with Alembic for migrations. Models use generic types so the same code runs on SQLite and Postgres.
- **Auth:**
  - LIFF endpoints: verify ID token by calling LINE's verify endpoint (or local JWKS validation), extract `sub` (LINE userId).
  - Ack endpoint: API key lookup against `api_keys` table.

### 3.3 Database (SQLite for MVP)

- **Engine:** SQLite for MVP; schema and migrations written portably so a switch to Postgres is config-only.
- **Migrations:** Alembic, autogenerated reviewed by hand.
- **Connections:** SQLAlchemy connection pool. SQLite uses `check_same_thread=False` and WAL mode for concurrent reads.
- **No image data** in DB — only references (GCS object paths) and metadata.

### 3.4 Storage backend (pluggable)

Image uploads go through a `StorageBackend` protocol. Two implementations exist; one is selected at boot by `STORAGE_BACKEND`. The application **never retains image bytes** regardless of which is active.

- **`NoopStorage` — default during v1 build.**
  - `issue_upload_url(object_path, content_type, size_bytes)` returns a URL pointing at a local sink endpoint: `PUT /api/v1/_storage/sink/{encoded_object_path}?token=<short-lived HMAC>`.
  - The sink endpoint validates the HMAC token (signed with `STORAGE_SINK_SECRET`, TTL `STORAGE_SIGNED_URL_TTL_SECONDS`), accepts the PUT, and **discards the body** with a `200`.
  - `delete_object(object_path)` is a no-op.
  - No GCS credentials required. Use during our v1 development and frontend testing.
- **`GCSStorage` — handover target.**
  - `issue_upload_url(...)` mints a real **V4 signed PUT URL** (≈10 min TTL) against the configured bucket using a service account with `roles/storage.objectCreator`.
  - `delete_object(...)` deletes the GCS object.
  - The data engineering team owns provisioning (bucket, lifecycle, IAM). Enabling this implementation is a **config change only** (`STORAGE_BACKEND=gcs`, GCS env vars populated) — no code or frontend change.

**Object path convention (identical for both backends):**
`{env}/{store_code}/{submission_date}/{shift}/{submission_id}/{session_key}/{uuid}.{ext}` — deterministic, debuggable, sortable; includes `submission_id` so a draft's uploads stay grouped even before final submit.

**Invariant:** the frontend never knows which backend is in use. It calls `POST /upload-urls`, receives a URL, and PUTs to it. That URL points at the local sink in `noop` mode and at `storage.googleapis.com` in `gcs` mode. The flow in §4.1 holds verbatim either way.

---

## 4. Data Flows

### 4.1 Image upload flow

The diagram below labels the third column "Storage" because the same flow runs against either `NoopStorage` (local sink endpoint) or `GCSStorage` (real GCS). The browser does not know which.

```
Browser                     Backend                  Storage
   │                           │                        │
   │ 1. POST /submissions      │                        │
   │   (LIFF ID token)         │                        │
   ├──────────────────────────►│                        │
   │                           │ verify LIFF token      │
   │                           │ resolve store          │
   │                           │ derive shift           │
   │                           │ insert draft           │
   │◄─── 201 {submission_id} ──┤                        │
   │                           │                        │
   │ 2. POST /upload-urls      │                        │
   │   {submission_id,         │                        │
   │    session_key,           │                        │
   │    filename, content_type}│                        │
   ├──────────────────────────►│                        │
   │                           │ build object path      │
   │                           │ sign V4 PUT URL        │
   │◄── 200 {url, object_path}─┤                        │
   │                           │                        │
   │ 3. PUT <signed_url>       │                        │
   │    (binary)               │                        │
   ├────────────────────────────────────────────────────►
   │                           │                        │
   │◄────────── 200 ──────────────────────────────────┤
   │                           │                        │
   │ 4. POST /submissions/     │                        │
   │      {id}/images          │                        │
   │   {session_key,           │                        │
   │    object_path, size,...} │                        │
   ├──────────────────────────►│                        │
   │                           │ persist image row      │
   │◄── 201 {image_id} ────────┤                        │
   │                           │                        │
   │ (repeat 2–4 per image)    │                        │
   │                           │                        │
   │ 5. POST /submissions/     │                        │
   │      {id}/submit          │                        │
   ├──────────────────────────►│                        │
   │                           │ validate session       │
   │                           │ minimums; mark         │
   │                           │ status='submitted'     │
   │◄── 200 {status} ──────────┤                        │
```

**Key points:**
- The submission is created first (draft) so the GCS object path can embed the real `submission_id`.
- Browser tells the backend after a successful PUT — this is acceptable for MVP; a v2 enhancement could verify via GCS HEAD or object-finalize event.
- Final submit re-validates minimums server-side; the UI check is not authoritative.

### 4.2 Comment submission flow

```
Browser                     Backend
   │                           │
   │ POST /comments            │
   │   (LIFF token, body)      │
   ├──────────────────────────►│
   │                           │ verify LIFF token
   │                           │ resolve store
   │                           │ derive shift (+override)
   │                           │ insert comment
   │◄── 201 {comment_id} ──────┤
```

### 4.3 Acknowledgement flow

LINE Flex Message actions cannot `POST` directly — they only support `uri` and `postback`. v1 therefore ships **two** flows that both land in the same `acknowledgements` table (BRD §4.3). Pick whichever fits the sender's situation; integration patterns are documented in [`docs/integrations/v1/FLEX_MESSAGE_ACK.md`](../../integrations/v1/FLEX_MESSAGE_ACK.md).

#### 4.3.a Server-to-server flow (Pattern B — Flex `postback` action → bot webhook)

Use when the sender has a bot processing LINE webhook events.

```
External bot/handler            Backend
       │                          │
       │ POST /acknowledgements   │
       │   X-API-Key: ...         │
       │   {line_user_id, ...}    │
       ├─────────────────────────►│
       │                          │ verify API key
       │                          │ idempotency check
       │                          │ insert ack row
       │◄── 201 {ack_id} ─────────┤
```

Single round-trip, simplest contract. `api_key_id` populated; identity provided by the caller.

#### 4.3.b LIFF-authenticated flow (Pattern A — Flex `uri` action → LIFF page)

Use when the Flex Message only has a `uri` action (no bot/webhook). Multi-hop on purpose, because LINE Flex `uri` can't carry credentials and can't `POST`.

```
Phone (LINE app)        LINE platform      ngrok tunnel        Vite/SPA           AckPage (JS)        Backend (FastAPI)     LINE OAuth API
       │                      │                  │                  │                   │                    │                       │
  ① TAP Flex button           │                  │                  │                   │                    │                       │
       │  uri=https://liff.line.me/<LIFF_ID>/ack?storeId=ST001&buttonId=…              │                    │                       │
       ├─────────────────────►│                  │                  │                   │                    │                       │
       │                      │                  │                  │                   │                    │                       │
       │                  ② LINE resolves LIFF_ID → configured Endpoint URL            │                    │                       │
       │                      │  (stashes path+query in `liff.state` query param)      │                    │                       │
       │                      │                  │                  │                   │                    │                       │
       │  ③ Redirect: GET https://<ngrok>/?liff.state=%2Fack%3FstoreId%3DST001%26…     │                    │                       │
       │◄──── 302 ────────────┤                  │                  │                   │                    │                       │
       │                      │                  │                  │                   │                    │                       │
       │  ④ GET /?liff.state=…                   │                  │                   │                    │                       │
       ├─────────────────────────────────────────►│                 │                   │                    │                       │
       │                      │                  │ pass through     │                   │                    │                       │
       │                      │                  ├─────────────────►│                   │                    │                       │
       │                      │                  │                  │ Vite serves       │                    │                       │
       │                      │                  │                  │ index.html + JS   │                    │                       │
       │                      │                  │◄─────────────────┤                   │                    │                       │
       │◄── 200 (HTML, JS bundle) ───────────────┤                  │                   │                    │                       │
       │                      │                  │                  │                   │                    │                       │
  ⑤ React mounts → BrowserRouter → LIFFBootstrap.useEffect()        │                   │                    │                       │
       │                      │                  │                  │                   │                    │                       │
       │  ⑥ liff.init({liffId})                  │                  │                   │                    │                       │
       │     (LIFF SDK calls LINE infra to bootstrap; reads `liff.state`               │                    │                       │
       │      and history.replaceState to '/ack?storeId=ST001&…')   │                   │                    │                       │
       │                      │                  │                  │                   │                    │                       │
  ⑦ LIFFBootstrap reads window.location & React-Router-navigates to '/ack?…'           │                    │                       │
       │  → AckPage mounts                       │                  │                   │                    │                       │
       │                      │                  │                  │                   │                    │                       │
  ⑧ AckPage.useEffect (useRef-guarded, fires once):                 │                   │                    │                       │
       │  - liff.getIDToken()  → JWT signed by channel <LIFF_CHANNEL_ID>                │                    │                       │
       │  - liff.getContext()  → {type:'group'|'room'|'utou', groupId/roomId/utouId}    │                    │                       │
       │  - URL params         → storeId, buttonId, optional devUserId                  │                    │                       │
       │                      │                  │                  │                   │                    │                       │
       │  ⑨ POST /api/v1/acknowledgements/liff (via ngrok → Vite proxy → uvicorn)      │                    │                       │
       │     Authorization: Bearer <id_token>    │                  │                   │                    │                       │
       │     {button_id, client_timestamp, context:{store_id, chat_type, chat_id}}      │                    │                       │
       │                      │                  │                  │                   ├───────────────────►│                       │
       │                      │                  │                  │                   │                    │                       │
       │                      │                  │                  │                   │            ⑩ HybridLIFFVerifier.verify():  │
       │                      │                  │                  │                   │               POST /oauth2/v2.1/verify     │
       │                      │                  │                  │                   │               body: id_token + client_id   │
       │                      │                  │                  │                   ├───────────────────────────────────────────►│
       │                      │                  │                  │                   │                                            │
       │                      │                  │                  │                   │  ⑪ 200 OK {iss, sub, aud, exp, iat}        │
       │                      │                  │                  │                   │◄───────────────────────────────────────────┤
       │                      │                  │                  │                   │                                            │
       │                      │                  │                  │                   │  ⑫ aud == LIFF_CHANNEL_ID? sub → line_user_id
       │                      │                  │                  │                   │     idempotency check on
       │                      │                  │                  │                   │     (line_user_id, button_id, client_ts)
       │                      │                  │                  │                   │     INSERT acknowledgements row (api_key_id=NULL)
       │                      │                  │                  │                   │                    │                       │
       │                      │                  │                  │                   │◄─── 201 {ack_id} ──┤                       │
       │                      │                  │                  │                   │                    │                       │
  ⑬ AckPage renders "Acknowledged #N"            │                  │                   │                    │                       │
       │  (after a short delay calls liff.closeWindow() so the user returns to chat)    │                    │                       │
```

**Per-hop notes (matched to numbers above):**

| # | Hop | What happens | Failure mode if misconfigured |
|---|---|---|---|
| ① | User → LINE app | Flex `uri` action with `liff.line.me/<LIFF_ID>/ack?...` | LIFF_ID typo → LINE shows "LIFF app not found" |
| ② | LINE platform | Resolves `LIFF_ID` to the configured **Endpoint URL** | Wrong Endpoint URL → "Unable to load feature client" |
| ③–④ | LINE → ngrok → Vite | `liff.state` query param carries the original path+query | If Endpoint URL has a path component (e.g. `/upload`), path appends incorrectly |
| ⑤ | React mount | `BrowserRouter` parses URL = `/` → falls through to `*` route unless intercepted | **`LIFFBootstrap` is essential** — without it the user sees the catch-all nav |
| ⑥ | LIFF SDK init | SDK calls LINE infrastructure to bootstrap, restores `liff.state` via `history.replaceState` | Endpoint URL mismatch → SDK throws "unable to load feature client"; missing `openid` scope → `getIDToken()` returns `null` |
| ⑦ | Bootstrap navigation | React Router 6 doesn't observe native `history.replaceState`, so `LIFFBootstrap` calls `navigate(target, {replace: true})` explicitly | Without this step, URL bar shows `/ack?…` but app still rendering the catch-all |
| ⑧ | AckPage one-shot effect | `useRef` guard prevents `StrictMode`/HMR from double-firing the POST | Without the guard, 2 rows land because each invocation generates a fresh `client_timestamp` |
| ⑨ | POST through tunnel | Vite proxies `/api/*` → uvicorn `:8273` | CORS / proxy missing → request never reaches backend |
| ⑩–⑪ | Backend → LINE verify | `client_id` must equal the channel-id prefix of the token's `aud` claim | Mismatch → LINE returns 400, backend returns 401 |
| ⑫ | DB insert | Unique constraint dedupes replays of the same `(user, button, client_ts)` | SQLite default `journal_mode=delete` + zero `busy_timeout` causes lock errors under concurrent readers — mitigated by WAL pragma (Architecture §3.3) |
| ⑬ | Render + close | `liff.closeWindow()` only succeeds when `liff.isInClient()` is true | Outside LINE WebView the page stays open — acceptable for dev |

**Hop count:** 5 network round-trips (① flex tap, ④ HTML, ⑥ LIFF bootstrap call, ⑨ ack POST, ⑩ LINE verify) for a single button press. Most are cached after the first session.

**Why not collapse this?** The hops fall out of three constraints we can't change:
- LINE Flex actions are GET-only (forces the LIFF redirect).
- LIFF tokens must be issued by LINE (forces hop ⑥).
- Backend can't trust a client-asserted `line_user_id` (forces hop ⑩).

---

## 5. API Design

All endpoints prefixed with `/api/v1`. JSON request/response. Errors use a uniform shape:

```json
{ "error": { "code": "string", "message": "string", "details": {} } }
```

### 5.1 LIFF endpoints (require LIFF ID token in `Authorization: Bearer <token>`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/me` | Returns resolved context: `line_user_id`, `store`, current `date`, derived `shift`. Used by frontend on page load. |
| `POST` | `/submissions` | Create draft submission. Body: `{ shift_override?: "morning"|"afternoon" }`. Returns `submission_id`. |
| `POST` | `/submissions/{id}/upload-urls` | Issue signed URL for one image. Body: `{ session_key, filename, content_type, size_bytes }`. Returns `{ url, object_path, expires_at }`. |
| `POST` | `/submissions/{id}/images` | Register an uploaded image. Body: `{ session_key, object_path, original_filename, content_type, size_bytes }`. |
| `DELETE` | `/submissions/{id}/images/{image_id}` | Remove an image from a draft (also deletes the GCS object). |
| `POST` | `/submissions/{id}/submit` | Finalize submission; validates session minimums. |
| `POST` | `/comments` | Submit a free-text comment. Body: `{ body, shift_override? }`. |
| `GET` | `/sessions-config` | Returns the list of sessions (key, Thai label, min/max, order). Lets the frontend stay data-driven. |

### 5.2 Acknowledgement endpoints

Two paths into the same `acknowledgements` table (BRD §4.3).

#### 5.2.a Server-to-server (requires `X-API-Key`)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/acknowledgements` | Log a click event. Body: `{ line_user_id, button_id?, context?, client_timestamp }`. Idempotent on `(line_user_id, button_id, client_timestamp)`. Returns `201 { ack_id }` on first insert; `200 { ack_id }` on replay. |

#### 5.2.b LIFF-authenticated (requires LIFF ID token in `Authorization: Bearer …`)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/acknowledgements/liff` | Same write, but `line_user_id` is taken from the verified token's `sub` claim instead of the body. Body: `{ button_id?, context?, client_timestamp }`. `context` is the natural place to record the URL-encoded `storeId` and the chat context (`type`, `groupId` / `roomId` / `utouId`) returned by `liff.getContext()`. Returns `201` / `200` like 5.2.a. `api_key_id` is stored as `NULL` for these rows. |

The LIFF channel-id used to verify tokens **must** match the channel of the `LIFF_ID` distributed in the Flex Message URI (`https://liff.line.me/<LIFF_ID>/ack?...`); otherwise verification fails with `aud` mismatch.

### 5.3 Health / ops

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/healthz` | Liveness. Returns `{ "status": "ok" }`. |
| `GET` | `/readyz` | Readiness — checks DB connectivity and that the configured `StorageBackend` reports ready (`NoopStorage` always ready; `GCSStorage` verifies SA JSON file exists and is parseable). |

### 5.4 Internal infrastructure routes

| Method | Path | Purpose |
|---|---|---|
| `PUT` | `/api/v1/_storage/sink/{encoded_object_path}` | Sink endpoint exposed **only when `STORAGE_BACKEND=noop`**. Validates the HMAC token in `?token=...`, accepts the body, discards it, returns `200`. Not exposed when `STORAGE_BACKEND=gcs`. Not called by application code — only by browsers redirected from `POST /upload-urls`. |

---

## 6. Data Model (physical, v1)

> All timestamps stored UTC. Display logic converts to `Asia/Bangkok` at the edge.

### `stores`
| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `code` | TEXT UNIQUE NOT NULL | Short code used in GCS paths. |
| `name` | TEXT NOT NULL | Display name. |
| `active` | BOOLEAN NOT NULL DEFAULT 1 | |
| `created_at` | TIMESTAMP NOT NULL | |

### `user_store_map`
| Column | Type | Notes |
|---|---|---|
| `line_user_id` | TEXT PK | |
| `store_id` | INTEGER FK → stores.id | |
| `created_at` | TIMESTAMP NOT NULL | |

### `sessions_config`
| Column | Type | Notes |
|---|---|---|
| `key` | TEXT PK | One of `store_audit_log`, `shelf_void`, `manpower`, `cafe_document`. |
| `label_th` | TEXT NOT NULL | |
| `min_required` | INTEGER NOT NULL | |
| `max_allowed` | INTEGER NULL | |
| `order_index` | INTEGER NOT NULL | |
| `active` | BOOLEAN NOT NULL DEFAULT 1 | |

### `submissions`
| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK (UUID) | UUID so it can be embedded in GCS paths from creation. |
| `store_id` | INTEGER FK → stores.id | |
| `line_user_id` | TEXT NOT NULL | |
| `submission_date` | DATE NOT NULL | Bangkok-local date. |
| `shift` | TEXT NOT NULL CHECK (shift IN ('morning','afternoon')) | |
| `shift_overridden` | BOOLEAN NOT NULL DEFAULT 0 | |
| `status` | TEXT NOT NULL CHECK (status IN ('draft','submitted')) | |
| `created_at` | TIMESTAMP NOT NULL | |
| `submitted_at` | TIMESTAMP NULL | Set when status flips to submitted. |

Index: `(store_id, submission_date, shift)` for fast lookups.

### `submission_images`
| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `submission_id` | TEXT FK → submissions.id | |
| `session_key` | TEXT FK → sessions_config.key | |
| `object_path` | TEXT NOT NULL | Storage-backend-agnostic. In `gcs` mode this is the GCS object key; in `noop` mode the same logical path is recorded even though no real object exists. |
| `original_filename` | TEXT | |
| `content_type` | TEXT | |
| `size_bytes` | INTEGER | |
| `created_at` | TIMESTAMP NOT NULL | |

Index: `(submission_id, session_key)`.

### `comments`
| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `store_id` | INTEGER FK → stores.id | |
| `line_user_id` | TEXT NOT NULL | |
| `submission_date` | DATE NOT NULL | |
| `shift` | TEXT NOT NULL | |
| `shift_overridden` | BOOLEAN NOT NULL DEFAULT 0 | |
| `body` | TEXT NOT NULL | |
| `created_at` | TIMESTAMP NOT NULL | |

### `acknowledgements`
| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `api_key_id` | INTEGER FK → api_keys.id, NULLABLE | Which API-key integration logged it. `NULL` for LIFF-authenticated rows (§5.2.b), where `line_user_id` itself is the authenticated principal. |
| `line_user_id` | TEXT NOT NULL | |
| `button_id` | TEXT NULL | |
| `context_json` | TEXT NULL | JSON-encoded free-form. |
| `client_timestamp` | TIMESTAMP NOT NULL | |
| `server_timestamp` | TIMESTAMP NOT NULL | |
| `created_at` | TIMESTAMP NOT NULL | |

Optional unique index for idempotency: `(line_user_id, button_id, client_timestamp)`.

### `api_keys`
| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `name` | TEXT NOT NULL | Human-readable label. |
| `key_hash` | TEXT NOT NULL UNIQUE | Argon2 / bcrypt hash; never store raw. |
| `active` | BOOLEAN NOT NULL DEFAULT 1 | |
| `created_at` | TIMESTAMP NOT NULL | |

---

## 7. Domain Rules

### 7.1 Shift derivation

```
local_now = utc_now.astimezone("Asia/Bangkok")
hour      = local_now.hour + local_now.minute/60

if 5.0 <= hour < 15.0:      shift = "morning"
else:                       shift = "afternoon"     # 15:00–03:00 next day

# Date binding for afternoon shift that crosses midnight:
if shift == "afternoon" and hour < 3.0:
    submission_date = (local_now - 1 day).date()
else:
    submission_date = local_now.date()
```

`shift_override` from the client wins, but `submission_date` is **always** computed server-side based on local time at submit (override changes the shift label, not the date).

### 7.2 Store resolution

```
1. If LIFF URL has ?storeId=XXX (forwarded to backend via header or body), use it.
   Validate it exists and is active.
2. Else, look up line_user_id in user_store_map.
3. Else, return 409 with code "STORE_NOT_RESOLVED" so the frontend prompts the user.
```

### 7.3 Session completeness

A submission is `submittable` iff for every `active` row in `sessions_config`:
`count(submission_images where session_key = config.key) >= config.min_required`.

---

## 8. Security

| Concern | Approach |
|---|---|
| LIFF token forgery | Verify ID token server-side via LINE's `verify` endpoint (or JWKS); reject expired or wrong-audience tokens. Extract `sub` as the canonical `line_user_id`. |
| API key theft | Hash at rest (`key_hash`); compare using constant-time. Allow rotation by deactivating old keys. Log key id (not key) on every ack. |
| Signed URL abuse | Short TTL (≤10 min), single-object scope, `PUT`-only, content-type constraint set at signing time. |
| File-type spoofing | Validate `content_type` against an allowlist (`image/jpeg`, `image/png`, `image/heic`, `image/webp`) before signing. |
| File-size abuse | Reject signing requests where `size_bytes` > 10 MB. GCS PUT will also fail beyond signed `x-goog-content-length-range`. |
| CORS | Only the LIFF origin and ops origins on the API; GCS bucket needs CORS configured for the LIFF origin to allow direct `PUT`. |
| SQL injection | SQLAlchemy parameterized queries only. No raw string SQL. |
| PII | Only LINE `userId` (opaque per channel) is stored. No names/phones. Comments may contain user-typed PII — flag this in operator docs. |
| Transport | HTTPS only. HSTS at the edge. |

---

## 9. Configuration

Environment variables (loaded via Pydantic Settings):

| Var | Purpose | Example |
|---|---|---|
| `APP_ENV` | `dev` / `staging` / `prod` | `prod` |
| `DATABASE_URL` | SQLAlchemy URL | `sqlite:///./app.db` or `postgresql+psycopg://...` |
| `LIFF_CHANNEL_ID` | LINE channel id for token aud validation | `1234567890` |
| `LIFF_VERIFY_MODE` | `remote` (call LINE) or `jwks` (local) | `remote` |
| `STORAGE_BACKEND` | `noop` (default during v1 build) or `gcs` (handover target) | `noop` |
| `STORAGE_SIGNED_URL_TTL_SECONDS` | TTL for issued upload URLs (both backends) | `600` |
| `STORAGE_SINK_SECRET` | HMAC secret for `NoopStorage` sink tokens. Required when `STORAGE_BACKEND=noop`. | `<random 32+ bytes>` |
| `GCS_BUCKET` | Target bucket. Required when `STORAGE_BACKEND=gcs`. | `tdshop-line-uploads` |
| `GCS_SIGNER_SA_JSON` | Path to service-account JSON. Required when `STORAGE_BACKEND=gcs`. | `/secrets/sa.json` |
| `ALLOWED_ORIGINS` | CORS allowlist | `https://liff.line.me,https://ops.example.com` |
| `LOG_LEVEL` | `INFO` / `DEBUG` | `INFO` |

Secrets (`GCS_SIGNER_SA_JSON` contents, API keys) come from the deploy environment's secret store, not from `.env` in production.

---

## 10. Folder Layout (target)

```
line_image_upload/
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/
│   └── app/
│       ├── main.py                # FastAPI app factory, router wiring
│       ├── core/
│       │   ├── config.py          # Pydantic Settings
│       │   ├── security.py        # LIFF verify, API key check
│       │   └── logging.py
│       ├── api/
│       │   ├── v1/
│       │   │   ├── me.py
│       │   │   ├── submissions.py
│       │   │   ├── comments.py
│       │   │   ├── acknowledgements.py
│       │   │   └── sessions_config.py
│       │   └── schemas/           # Pydantic request/response models
│       ├── domain/
│       │   ├── shift.py
│       │   ├── store_resolver.py
│       │   └── session_rules.py
│       ├── services/
│       │   ├── gcs_signer.py
│       │   └── submission_service.py
│       ├── repositories/
│       │   ├── submissions.py
│       │   ├── comments.py
│       │   ├── acks.py
│       │   └── stores.py
│       └── db/
│           ├── base.py            # SQLAlchemy Base, session factory
│           └── models.py
│
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── liff/
│       │   └── client.ts          # liff.init, getIDToken
│       ├── api/
│       │   └── client.ts          # fetch wrapper with auth header
│       ├── pages/
│       │   ├── UploadPage.tsx
│       │   └── CommentPage.tsx
│       └── components/
│           ├── SessionUploader.tsx
│           └── ShiftBadge.tsx
│
├── docs/
│   ├── brd/v1/BRD.md
│   └── architecture/v1/ARCHITECTURE.md       ← this document
│
└── README.md
```

---

## 11. Local Development

Step-by-step runbook lives in [`docs/local-dev/v1/LOCAL_DEV.md`](../../local-dev/v1/LOCAL_DEV.md); this section is the authoritative model.

**Primary mode — "Mode B": laptop code + HTTPS tunnel + real LINE.**
- Backend and frontend run on the developer's laptop. A tunnel (`ngrok` recommended; `cloudflared` acceptable) exposes the frontend over HTTPS. A **dev LIFF channel** (separate from prod) is configured in the LINE Developer console with the tunnel URL as its Endpoint URL. The developer opens the LIFF link inside the actual LINE app on a phone; the WebView calls the tunnel → laptop. Real LIFF token verification is exercised end-to-end.
- **Storage defaults to `noop`** during the v1 build — the sink endpoint discards uploaded bytes; only metadata persists. No GCS credentials required. The data engineering team flips `STORAGE_BACKEND=gcs` at handover; no code change.
- SQLite file lives in `backend/app.db`.

**Standard commands (with backend venv active):**
- **Backend:** `uvicorn app.main:app --reload --port 8273` (Python 3.11+, venv per CLAUDE.md §1.3).
- **Frontend:** `pnpm dev` (or `npm run dev`); Vite proxy to backend at `:8273`.
- **DB:** `alembic upgrade head` creates `app.db`. Seed script populates `stores`, `user_store_map`, `sessions_config`, and a dev `api_keys` row for the ack endpoint.
- **Tunnel:** `ngrok http 5273` (free tier prints a fresh URL each run; paid plans support a reserved subdomain so the LIFF Endpoint URL doesn't have to be updated every restart).

**Fallback only — dev-bypass token (offline / no LINE access):**
- When and only when `APP_ENV=dev`, the backend honors `?devUserId=Uxxx` in place of a verified LIFF ID token, and the frontend skips `liff.init()`. **This bypass must never be active in any deployed environment** — enforced by a startup check that hard-fails if `APP_ENV != dev` and the bypass code path is reachable.

**LIFF channel hygiene:**
- Maintain at least two LIFF channels: `dev` (points to tunnel) and `prod` (points to deployed URL). Never reuse the prod LIFF for local testing.

---

## 12. Deployment Topology

### 12.1 Phase 0 – Phase 3 (current): laptop + ngrok

Decision (2026-05-22): the "deployed dev env" through Phase 3 is the developer's laptop, exposed via `ngrok`. No cloud hosting yet.

```
   LINE app on phone
         │ HTTPS
         ▼
   ngrok edge  ──── ngrok HTTPS tunnel ────►  laptop (port 5273)
                                                 │
                                                 ▼
                                        Vite dev :5273
                                                 │ proxy /api
                                                 ▼
                                        uvicorn :8273
                                                 │
                                                 ▼
                                        SQLite (file: backend/app.db)
                                                 +
                                        NoopStorage sink (bytes discarded)
```

**Why this works for now:**
- LIFF requires HTTPS — ngrok provides it.
- Storage is `noop`, so no GCS bucket/IAM required.
- SQLite as a local file is fine for single-developer load.
- ID token verification, API-key auth, request-id, structured logs all behave the same as they would in cloud.

**Limitations of this topology:**
- Only reachable while the laptop is awake and ngrok is running.
- Free-tier ngrok rotates the URL on each restart, forcing a LIFF Endpoint URL update each time. A paid static-domain ngrok plan removes this.
- Not suitable for pilot stores hitting the system independently → Phase 4 reintroduces cloud hosting.

### 12.2 Phase 4+ (pilot prep): cloud (reference topology)

This is the target once pilot stores are onboarded. **No work happens here during Phase 0–3.**

```
                ┌────────────────────────┐
                │     Reverse proxy /    │
                │      load balancer     │  (TLS termination, HSTS)
                └──────────┬─────────────┘
                           │
                ┌──────────▼─────────────┐
                │   FastAPI container    │  (uvicorn, 2–4 workers)
                │   serves /api/*        │
                │   serves static SPA    │
                └──────────┬─────────────┘
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
        ┌──────────┐             ┌────────────┐
        │  SQLite  │             │    GCS     │
        │ (volume) │             │  (bucket)  │
        └──────────┘             └────────────┘
```

**Notes for the cloud topology:**
- Single container is acceptable for MVP. SQLite lives on a persistent volume.
- Scale path: replace SQLite with Postgres, run multiple FastAPI replicas behind the LB. No code changes beyond `DATABASE_URL`.
- LIFF endpoint URL must be HTTPS and registered in the LINE Developer console.
- Storage flips to `gcs` at handover (Architecture §3.4). The data engineering team owns the bucket; no code change here.

---

## 13. Observability

- **Logs:** Structured JSON (`structlog` or stdlib + JSON formatter). Include `request_id`, `line_user_id` (when present), `store_id`, `submission_id`. Never log image bytes or full ID tokens.
- **Metrics (v1 minimum):** Request count and latency per route, signed-URL issuance count, ack event count, DB error count. Exposed via `/metrics` if Prometheus is available; otherwise log-based.
- **Tracing:** Out of scope for v1; structure code so OpenTelemetry can be added later without rework.
- **Alerts (proposed):** 5xx rate > 1% over 5 min; readiness failures; signing failures spike.

---

## 14. Testing Strategy

| Layer | What we test | Tools |
|---|---|---|
| Unit | Shift derivation, store resolver, session-rule validator, GCS path builder. | `pytest`. |
| Integration | API routes against a real SQLite + fake-gcs-server. LIFF verify mocked. | `pytest` + `httpx.AsyncClient`. |
| Frontend | LIFF flow happy-path with mocked `@line/liff`; session uploader behavior; required-counts gating. | Vitest + React Testing Library. |
| Manual | Real LINE LIFF on iOS and Android (LINE in-app browser quirks). | Manual checklist. |

---

## 15. Migration Path (v1 → v2)

Designed in so v2 is mostly additive:

- **SQLite → Postgres:** swap `DATABASE_URL`, rerun Alembic. Schema is portable.
- **Sessions configurability:** already a DB table; v2 adds an admin UI.
- **Read APIs / dashboards:** add new routers under `/api/v1/admin/*` or `/api/v2/...`; existing write paths untouched.
- **GCS finalize verification:** add a GCS Pub/Sub subscriber that confirms object presence and flips an `image_verified` flag, eliminating client-reported success.
- **Multi-region / HA:** front with a load balancer, move DB off the app box, store config in secret manager.

---

## 16. Open Items

These mirror BRD §9, with architecture-flavored notes:

- **Per-session max image counts** — DB has the column; need values.
- **Draft resumability across page reloads** — `submissions` table already supports it; need a `GET /submissions/draft` endpoint and UI behavior decision.
- **Ack idempotency** — index is sketched; decide whether to enforce in v1.
- **Comment edits** — would require an `updated_at` column and a `PATCH` route; deferred unless requested.
- **API-key provisioning workflow** — for v1, seed via migration/CLI; v2 may need an admin UI.
- **English UI variant** — only affects frontend i18n setup; trivial to defer.
