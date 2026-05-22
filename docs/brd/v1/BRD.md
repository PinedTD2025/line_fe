# Business Requirements Document — LINE Image Upload & Submission Platform

**Version:** 1.0
**Status:** Draft
**Date:** 2026-05-22
**Owner:** Pined Laohapiengsak (pined.lao@tdshop.io)

---

## 1. Purpose

Build a web application accessible via **LINE LIFF** that lets store/branch staff submit operational documentation (images and free-text comments) and lets external systems log user acknowledgements through a backend API.

The platform consolidates three independent capabilities behind one backend, one database, and a small set of LIFF pages:

1. **Image upload page** — multi-session image submission for shift handover.
2. **Comment form page** — free-text comment submission.
3. **Acknowledgement API** — backend-only endpoint that records click events triggered by buttons rendered in an external system.

---

## 2. Scope (v1)

### In scope
- LIFF-based frontend (React + Vite).
- Backend API (Python FastAPI).
- Local SQLite database for MVP (schema designed to migrate to Postgres later).
- Pluggable **storage backend** for image uploads: default **`noop`** (metadata-only — bytes discarded by a local sink endpoint) during our v1 build, swappable to **GCS** by a single config flip once the data engineering team provisions the bucket. The application never retains image bytes regardless of backend; in `gcs` mode the bucket's lifecycle is managed by a separate project.
- Auto-assignment of `store/branch`, `date`, and `shift` to each submission (with manual override for shift).
- Acknowledgement logging endpoint consumed by an external button system.

### Out of scope (v1)
- User authentication / login (identity is established via LINE LIFF).
- Admin UI to manage sessions, stores, or user mappings (will be configurable via DB seed / config file in v1; admin UI deferred to a later version).
- Reporting, analytics, or dashboards over the collected data.
- Image processing, OCR, or downstream workflow automation.
- GCS lifecycle/retention (owned by a separate project).
- Notifications back to LINE users.

---

## 3. Users & Access

| Actor | How they access | Identity |
|---|---|---|
| Store/branch staff | LINE LIFF (inside LINE app) | LINE `userId` (no app login) |
| External button system | Server-to-server HTTP call to the Ack API | API key / token (TBD) |
| Admin (operational) | Direct DB/config (v1 — no UI) | n/a |

**Store mapping rule (priority order):**
1. If the LIFF URL contains a `storeId` query parameter, use it. (Recommended primary mechanism — one LIFF link per store.)
2. Else, look up the LINE `userId` in a `user_store_map` table.
3. Else, the user is prompted to select a store on first use; selection is persisted.

---

## 4. Functional Requirements

### 4.1 Image Upload Page (LIFF)

**Goal:** allow staff to upload images grouped into fixed sessions, tied to a store/date/shift context.

**Sessions (v1 — fixed, configurable later):**

| # | Session key | Session label (Thai) | Min images | Max images | Required |
|---|---|---|---|---|---|
| 1 | `store_audit_log` | ใบส่งกะ | 1 | TBD (suggest 10) | Yes |
| 2 | `shelf_void` | รูปรูโล่ง | **30** | TBD (suggest 60) | Yes |
| 3 | `manpower` | รูปกำลังพล | 1 | TBD (suggest 10) | Yes |
| 4 | `cafe_document` | ใบงาน cafe | 1 | TBD (suggest 10) | Yes |

**Behavior:**
- Page shows all 4 sessions in a single submission flow.
- Each session displays current count vs. required minimum and a status indicator (incomplete / complete).
- User can add or remove images within a session before final submission.
- Submission is blocked until every session meets its minimum.
- On submit, the system records one **Submission** (store + date + shift + LINE userId + timestamp) and N **Image** rows linking to the GCS object paths.

**Image handling:**
- Uploads use a **pluggable storage backend** selected by the `STORAGE_BACKEND` env var. During our v1 build the default is **`noop`**: the browser PUTs to a local sink endpoint, bytes are **discarded**, and only metadata is persisted. When the data engineering team is ready, flipping `STORAGE_BACKEND=gcs` switches to real GCS V4 signed URLs with no frontend or domain-code changes.
- Regardless of backend, accepted formats: `image/jpeg`, `image/png`, `image/heic`, `image/webp`.
- Per-file size cap: **10 MB** (v1 default; revisit if needed).
- Each upload is recorded in the DB with: object path (assigned by the backend at sign time), original filename, content type, size, session key, and the parent submission id.

**Submission context (auto-assigned, with override):**
- `store_id`: per store mapping rule above.
- `submission_date`: server date in `Asia/Bangkok` at submit time.
- `shift`: derived from local time:
  - **Morning shift:** 05:00 – 15:00 (inclusive of 05:00, exclusive of 15:00)
  - **Afternoon shift:** 15:00 – 03:00 next day
  - Manual override allowed via a shift selector on the form.
- `line_user_id`: captured from LIFF profile.

### 4.2 Comment Form Page (LIFF)

**Goal:** allow staff to submit a free-text comment tied to the same store/date/shift context.

**Fields:**
- `comment` (textarea, required, recommended max 2000 chars).
- Context auto-captured: `store_id`, `submission_date`, `shift` (auto + override), `line_user_id`, `created_at`.

**Behavior:**
- Single textarea + submit button.
- After successful submission, show a success state and allow submitting another comment.
- No edit/delete from the LIFF UI in v1.

### 4.3 Acknowledgement API

**Goal:** an external system renders an acknowledgement button (LINE Flex Message). When a user taps it, the click is recorded in our DB.

LINE Flex Messages support only `uri` and `postback` actions — neither can `POST` directly. v1 therefore supports two paths into the same `acknowledgements` table:

#### 4.3.a Server-to-server (`POST /api/v1/acknowledgements`)
For external bots / handlers that already process LINE webhook postbacks. Auth: `X-API-Key`. This is the original integration path; see [`docs/integrations/v1/FLEX_MESSAGE_ACK.md`](../../integrations/v1/FLEX_MESSAGE_ACK.md).

#### 4.3.b LIFF-authenticated (`POST /api/v1/acknowledgements/liff`)
For Flex Messages whose **`uri` action** points at our LIFF `/ack` page. The page reads `?storeId=`/`?buttonId=` from the URL, calls `liff.getContext()` to capture the originating chat (`group`/`room`/`utou`), and POSTs to the backend with a LIFF ID token in `Authorization: Bearer …`. No API key needed — the user's identity comes from the verified token's `sub` claim.

Both endpoints share the same idempotency rule on `(line_user_id, button_id, client_timestamp)` and write to the same table; `api_key_id` is populated for path 4.3.a and `NULL` for path 4.3.b.

**Endpoint (illustrative):** `POST /api/v1/acknowledgements`

**Request payload (minimum required):**
```json
{
  "line_user_id": "U1234567890abcdef...",
  "button_id": "optional-identifier-from-external-system",
  "context": { "free_form": "optional metadata" },
  "client_timestamp": "2026-05-22T10:15:00+07:00"
}
```

**Server behavior:**
- Authenticate the caller via API key (header `X-API-Key`, value provisioned per integration).
- Record: `line_user_id`, `button_id`, `context` (JSON), `client_timestamp`, `server_timestamp`.
- Return `201 Created` with the stored event id.
- Idempotency (optional v1): if the same `(line_user_id, button_id, client_timestamp)` is sent twice, return the existing record instead of creating a duplicate.

**No querying API in v1** — this is a write-only log. A read API can be added later if needed.

---

## 5. Non-Functional Requirements

| Area | Requirement |
|---|---|
| Availability | Best-effort for MVP; no formal SLA in v1. |
| Performance | Page load < 3s on 4G; signed URL issuance < 500ms. |
| Concurrency | Should handle ≥ 50 concurrent submissions across stores. |
| Data retention | App DB keeps submission metadata indefinitely in v1. Image bytes live in GCS and are managed by a separate project's lifecycle policy. |
| Security | API key auth on the acknowledgement endpoint. LIFF endpoints verify LINE ID token server-side. No PII beyond LINE userId is captured. |
| Localization | UI labels in Thai (sessions are Thai). System messages in Thai with English fallback acceptable. |
| Timezone | All shift / date logic in `Asia/Bangkok`. Timestamps stored in UTC ISO-8601. |
| Logging | Structured request logs; image upload events; ack events. No image content logged. |

---

## 6. Technical Architecture (v1)

**Frontend:** React + Vite, LIFF SDK
**Backend:** Python FastAPI (uvicorn)
**Database:** SQLite (MVP) — schema written to be portable to Postgres
**Object storage:** Google Cloud Storage (signed URL upload from browser)
**Deployment:** TBD (single container acceptable for MVP)

**High-level data flow — image upload:**
1. Browser (LIFF) requests a signed upload URL from backend, providing session key and filename/content-type.
2. Backend authenticates the LIFF ID token, generates a signed URL scoped to a deterministic GCS object path (`{env}/{store}/{date}/{shift}/{submission_id}/{session_key}/{uuid}.{ext}`), and returns it.
3. Browser PUTs the file directly to GCS.
4. Browser notifies backend of success; backend persists the image metadata row.
5. When all sessions meet minimums, user clicks **Submit**; backend marks the submission as complete.

**High-level data flow — acknowledgement:**
1. External system calls `POST /api/v1/acknowledgements` with API key + payload.
2. Backend validates, persists, returns 201.

---

## 7. Data Model (logical, v1)

> Field names indicative; final names settled during build.

**`stores`**
- `id` (pk), `code`, `name`, `created_at`

**`user_store_map`** *(fallback mapping for users not coming via per-store LIFF URL)*
- `line_user_id` (pk), `store_id` (fk), `created_at`

**`submissions`** *(one row per completed image-upload submission)*
- `id` (pk), `store_id` (fk), `line_user_id`, `submission_date`, `shift` (`morning` / `afternoon`), `shift_overridden` (bool), `status` (`draft` / `submitted`), `created_at`, `submitted_at`

**`submission_images`**
- `id` (pk), `submission_id` (fk), `session_key` (one of `store_audit_log`, `shelf_void`, `manpower`, `cafe_document`), `gcs_object_path`, `original_filename`, `content_type`, `size_bytes`, `created_at`

**`comments`**
- `id` (pk), `store_id` (fk), `line_user_id`, `submission_date`, `shift`, `shift_overridden` (bool), `body`, `created_at`

**`acknowledgements`**
- `id` (pk), `line_user_id`, `button_id` (nullable), `context_json` (nullable), `client_timestamp`, `server_timestamp`, `api_key_id` (which integration logged it), `created_at`

**`sessions_config`** *(v1 may seed this even though "fixed", to ease v2 configurability)*
- `key`, `label_th`, `min_required`, `max_allowed`, `order`, `active`

---

## 8. Acceptance Criteria (v1)

1. A LINE user opens the LIFF upload page, sees 4 named sessions in Thai, and can upload images directly to GCS without the backend storing the file bytes.
2. The system blocks submission until ใบส่งกะ ≥1, รูปรูโล่ง ≥30, รูปกำลังพล ≥1, ใบงาน cafe ≥1 are met.
3. Each successful submission has the correct `store_id`, `submission_date`, and `shift` automatically assigned, with the shift override working when the user changes it.
4. A LINE user can submit a free-text comment which is stored with the correct store/date/shift context.
5. An external server can `POST /api/v1/acknowledgements` with a valid API key and have the click event persisted; invalid or missing API keys are rejected with 401.
6. All Thai labels render correctly on iOS and Android LINE in-app browsers.

---

## 9. Open Questions

- Per-session **maximum** image counts not finalized (suggested defaults in §4.1).
- Should an in-progress (draft) submission be resumable across LIFF page reloads, or is each session re-started?
- Acknowledgement API: should we support idempotency in v1 or defer? (Currently listed as optional.)
- Should comments be append-only (current assumption) or editable within a short window?
- How will API keys for the acknowledgement endpoint be provisioned and rotated?
- Multi-language: any need for an English UI variant, or Thai-only v1?

---

## 10. Versioning & Roadmap

**v1 (this document)** — Fixed sessions, LIFF + GCS direct upload, SQLite, write-only ack API.

**Candidates for later versions** *(non-binding):*
- Admin UI to manage stores, sessions, and user/store mappings.
- Postgres migration.
- Read APIs for submissions, comments, and acknowledgements.
- Reporting / dashboards.
- Image thumbnails or previews.
- Idempotency and replay protection on the ack API.
- Push/LINE notifications.
