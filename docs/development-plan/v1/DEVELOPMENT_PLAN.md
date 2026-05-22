# Product Development Plan — LINE Image Upload & Submission Platform

**Version:** 1.0
**Status:** Draft
**Date:** 2026-05-22
**Owner:** Pined Laohapiengsak (pined.lao@tdshop.io)
**Companions:** [`docs/brd/v1/BRD.md`](../../brd/v1/BRD.md), [`docs/architecture/v1/ARCHITECTURE.md`](../../architecture/v1/ARCHITECTURE.md)

---

## Constraints driving the plan

| Constraint | Value |
|---|---|
| Target | First useful release in **2–3 weeks**; full v1 launch around **3–4 weeks** |
| Build mode | **AI-assisted** — owner drives, Claude implements, owner reviews each step |
| Feature priority order | **1. Acknowledgement API → 2. Comment form → 3. Image upload** |
| Rollout | **Pilot 3–5 stores**, soak ~1 week, then full rollout |
| Prereqs already in place | GCS bucket + service account, LIFF channel, hosting target |
| Prereqs to set up | Public domain + HTTPS cert, CI/CD, monitoring basics |
| External integration | Ack button = **LINE Flex Message** (built by another team). Pilot testing via **LINE Flex Message Simulator** |

---

## Phase map (one-glance view)

```
Week 1                  Week 2                  Week 3                 Week 4
┌──────────┬───────────┐ ┌────────────────────┐ ┌────────────────────┐ ┌──────────┐
│ P0       │ P1        │ │ P2                 │ │ P3                 │ │ P4 / P5  │
│ Founda-  │ Ack API   │ │ Comment form       │ │ Image upload       │ │ Pilot +  │
│ tions    │ (live in  │ │ (LIFF SPA, store/  │ │ (4 sessions, GCS   │ │ rollout  │
│          │  dev)     │ │  shift logic)      │ │  signed-URL flow)  │ │          │
│ 1–2 days │ 2–3 days  │ │ 3–4 days           │ │ 5–6 days           │ │ 5–7 days │
└──────────┴───────────┘ └────────────────────┘ └────────────────────┘ └──────────┘
```

Days are working days, sequential. Some prep work for the next phase can overlap with review of the current one — e.g., LIFF scaffolding can be drafted while ack API is being reviewed.

---

## Phase 0 — Foundations *(1–2 days)*

**Goal:** make every later phase fast by paying setup cost once.

**In scope:**
- Monorepo layout per architecture §10 (`backend/`, `frontend/`, `docs/`).
- Backend skeleton: FastAPI app factory, settings (Pydantic), structured JSON logging, `/healthz`, `/readyz`.
- DB plumbing: SQLAlchemy 2.x, Alembic baseline migration, SQLite `app.db` for dev.
- Frontend skeleton: Vite + React + TS, routing for `/upload` and `/comment`, empty page stubs, LIFF client wrapper (uninitialized).
- Core middleware: CORS allowlist, request ID, error envelope.
- API-key auth primitive (`api_keys` table, hashing helper, dependency).
- LIFF token verifier (stub interface; real verification wired in P2).
- **Phase 0 "deployed dev env" = laptop + `ngrok`.** Decision (2026-05-22): cloud hosting + custom domain + TLS cert are deferred to Phase 4 (pilot prep). For Phase 0–3, every "deployed" reference points to the live ngrok HTTPS URL. Public domain + HTTPS cert provisioning therefore moves to Phase 4.
- **Local-dev tunnel set up** (`ngrok` recommended) and a **dev LIFF channel** registered in the LINE console pointing at the tunnel URL. Runbook: [`docs/local-dev/v1/LOCAL_DEV.md`](../../local-dev/v1/LOCAL_DEV.md). This is the Mode B path from Architecture §11 and is required before any LIFF code lands in P2.
- Minimal CI: lint (ruff/eslint), tests (pytest/vitest), Alembic upgrade dry-run.

**Out of scope:**
- Any of the three feature endpoints.
- Real LIFF integration (only the stub).

**Exit criteria:**
- `GET /healthz` and `GET /readyz` return 200 in the deployed dev environment over HTTPS.
- A throwaway `POST` route gated by API-key dep returns 401 without a key and 200 with one.
- Alembic upgrade runs clean on a fresh DB.
- Frontend builds and serves at the deployed URL; route stubs render.

**Risks / unknowns:**
- ~~Domain + cert provisioning lag (DNS propagation).~~ Not applicable — Phase 0 dev env is laptop + ngrok (cloud deploy deferred to Phase 4).

**Status (closed-out 2026-05-22):** Phase 0 complete; clear to start Phase 1. See [`PHASE_0_TASKS.md`](PHASE_0_TASKS.md) "Completion notes" for environment deviations.

**Phase 0 retro (one-line items):**
- 16 backend + 3 frontend tests green; uvicorn smoke confirmed `/healthz`, `/readyz`, `X-Request-ID` round-trip locally and through ngrok.
- LIFF stub Upload page rendered inside the LINE WebView on a real phone — Mode B working end-to-end.
- Real surprises along the way (all documented): broken brew Python 3.12 bottle on macOS 26.2 → routed through pyenv 3.12.10; `pnpm` absent on machine → used `npm` (already an acceptable alternative); port 8000 occupied by another local project → moved backend to `:8273` to match the `:5273` frontend; Vite's `allowedHosts` blocked ngrok 403 until set to `true`; `/healthz` and `/readyz` aren't under `/api` → explicit Vite proxy entries added; the one real bug — `tsc -b` was emitting a stale `vite.config.js` that shadowed the `.ts` source, defeating every config change — root-caused (composite-mode emit) and removed.
- Cloud deploy + custom domain + TLS cert deferred to Phase 4 (pilot prep).
- Open issue carried into Phase 2: LIFF channel-ID mismatch between `backend/.env` (`1604462086`) and `frontend/.env` `VITE_LIFF_ID` (channel-id prefix `2010122569`). Harmless for the Phase 0 stub smoke, but must be reconciled before Phase 2 wires real LIFF token verification.

---

## Phase 1 — Acknowledgement API *(2–3 days)*

**Goal:** unblock the LINE Flex Message team with a documented, deployed endpoint they can hit from the simulator.

**In scope:**
- `POST /api/v1/acknowledgements` per architecture §5.2:
  - `X-API-Key` auth via Phase 0 primitive.
  - Persist `line_user_id`, `button_id`, `context_json`, `client_timestamp`, `server_timestamp`, `api_key_id`.
  - Return `201 { ack_id }`.
- Migration for `acknowledgements` table.
- **Optional idempotency** — decided here (default: defer to v2, but the unique index is cheap to add now).
- OpenAPI spec auto-published at `/docs` and `/openapi.json`.
- Seed one **pilot** API key for the flex-message team; record it in a secrets doc only.
- Test plan: `curl` recipe + LINE Flex Message Simulator postback test recorded as a short guide.

**Out of scope:**
- Any read API (write-only per BRD).
- Admin UI for keys (manual seed via migration/CLI).

**Exit criteria:**
- Flex-message team can send a postback that lands in the DB; success/error responses match the contract.
- OpenAPI page is accessible from the dev URL.
- Negative tests pass: missing key → 401, malformed body → 422, inactive key → 401.

**Deliverable for stakeholders:**
- One-page integration doc: endpoint URL, payload, headers, sample `curl`, sample Flex Message JSON snippet that triggers it.

**Risks / unknowns:**
- ~~Flex Message can only do postback or URI actions — confirm the other team will use a server-side postback handler that calls our endpoint (vs. trying to call us directly from the Flex action, which isn't possible from LINE's side).~~ Resolved in Phase 1.5: we now ship **both** integration patterns (URI→LIFF and postback→bot), documented in `docs/integrations/v1/FLEX_MESSAGE_ACK.md`.

**Status (closed-out 2026-05-22):** Phase 1 complete (incl. Phase 1.5). 30 backend + 5 frontend tests green; real LINE phone smoke verified end-to-end (`U073dcd5e…`-class userId, `api_key_id=NULL`, `context.{store_id,chat_type,chat_id}` populated, exactly one row per tap).

**Phase 1 retro (lessons that affect later phases):**
- **Phase 1.5 ballooned the scope** — we shipped LIFF-authenticated `/acknowledgements/liff` + frontend `/ack` page in addition to the planned server-to-server endpoint. Worth it because the Flex team's `uri`-action constraint would have blocked the original integration plan otherwise.
- **Five incidental fixes shipped along the way**, all documented in `CHANGELOG.md`: backend port collision (`:8000` → `:8273`), Vite stale `vite.config.js` shadowing `.ts`, Vite `allowedHosts` + ops-route proxy entries for ngrok, LIFF channel-ID typo (Messaging API id ≠ LINE Login id — only the LINE Login channel can verify LIFF tokens), and SQLite `journal_mode=WAL` + `busy_timeout`. Phase 2 onward inherits the fixes.
- **LIFF state restoration is a thing**: a Flex `uri` tap arrives as `?liff.state=<encoded path>`, not the encoded path itself. The root-level `LIFFBootstrap` component handles this for the whole SPA — Phase 2's comment form and Phase 3's upload page will benefit without extra work.
- **`StrictMode` + `useEffect` + non-idempotent client-generated values** (e.g., `client_timestamp = new Date().toISOString()`) double-write to the DB unless guarded. Phase 2/3 must apply the same `useRef` guard pattern when doing one-shot POSTs.
- **Open issue still carried into Phase 2:** the integration doc has not yet been physically handed off to the Flex Message team (Block 5.2). Not gating any further dev work.

---

## Phase 2 — Comment form *(3–4 days)*

**Goal:** ship the simplest LIFF page end-to-end so the LIFF + store/shift + DB pipeline is proven before the harder image upload phase.

**In scope:**
- LIFF init in the SPA (real `liff.init`, ID token + profile fetch).
- Backend LIFF ID token verification (real, not stub) — `aud` matches `LIFF_CHANNEL_ID`.
- `GET /api/v1/me` — returns `{ line_user_id, store, submission_date, shift }`.
- Store resolution per architecture §7.2:
  - LIFF URL `storeId` param → `user_store_map` → `STORE_NOT_RESOLVED` error.
- Shift derivation per architecture §7.1 (including the afternoon-shift midnight-cross date rule).
- `POST /api/v1/comments` with body `{ body, shift_override? }`.
- `comments` table migration.
- Comment page UI: textarea, character counter, submit, success state, "submit another" affordance.
- Shift badge + manual-override control (shared component used again in P3).
- Seed script for `stores` (pilot stores) and `user_store_map` (test users).
- Manual test checklist in real LINE on **iOS and Android**.

**Out of scope:**
- Edit/delete of comments.
- Read API for comments.

**Exit criteria:**
- A pilot test user, opening the LIFF link with a `storeId` param, can submit a comment that lands in the DB with the correct store, date, shift, and `line_user_id`.
- Override changes the stored `shift` and sets `shift_overridden=true`.
- Token forgery (bad audience / expired) → 401.

**Risks / unknowns:**
- LINE in-app browser quirks on Android (file picker, viewport). Comment form is simple enough to surface most of them early — that's the point.
- Confirm timezone behavior on actual devices (some Android builds report odd locale).

**Status (AI work complete 2026-05-22; awaiting USER phone smoke):** 60 backend + 8 frontend tests green; local `curl` smoke confirms `/me` → 200 with resolved store/shift/date and `/comments` → 201 with row persisted (`line_user_id`, `store_id=1 ST001`, `submission_date=2026-05-22`, `shift=morning`, `shift_overridden=False`).

**Phase 2 retro (lessons for Phase 3):**
- **Domain logic separated from routers.** `app/domain/shift.py` and `app/domain/store_resolver.py` are pure functions with their own unit tests. Phase 3's `session_rules.py` (count vs. minimum check) should follow the same pattern.
- **`?storeId=` query param + `user_store_map` fallback both work.** Phase 3 inherits the same `resolve_store` dep — no extra code needed.
- **Shift derivation handles afternoon-spillover-into-next-day correctly.** Tested at 12 boundary points across 05:00, 15:00, 03:00; one calendar edge case kicks the `submission_date` to the previous Bangkok day (00:00–02:59).
- **CommentPage as a template for UploadPage.** Same shape — `useRef` once-fire guard, useSearchParams for URL params, LIFF token via `safeGetIDToken`, "Acknowledged"-style success state, Diagnostics pane on error. Phase 3 should lift this directly.
- **Open items still carried into Phase 3:** Block 5.2 (Phase 1) — flex-message-team handover of `FLEX_MESSAGE_ACK.md`; Block 7.2 (Phase 2) — real phone smoke of `/comment` form.

---

## Phase 3 — Image upload *(5–6 days)*

**Goal:** the headline feature — 4-session image upload with GCS signed-URL flow, gated by per-session minimums (notably `shelf_void` ≥30).

**In scope:**
- Seed `sessions_config` with the 4 keys per BRD §4.1: `store_audit_log`, `shelf_void`, `manpower`, `cafe_document`.
- `GET /api/v1/sessions-config` (data-drives the UI).
- **`StorageBackend` protocol with two implementations** (architecture §3.4): `NoopStorage` (default for our v1 build — local sink endpoint, bytes discarded) and `GCSStorage` (handover target — real V4 signed URLs). Selected by `STORAGE_BACKEND` env var. The data engineering team flips to `gcs` after we hand over; no code or frontend changes.
- Internal sink route `PUT /api/v1/_storage/sink/{object_path}` exposed only when `STORAGE_BACKEND=noop`; validates HMAC token, discards body, returns 200.
- Submission lifecycle (architecture §4.1):
  - `POST /api/v1/submissions` — create draft, returns `submission_id` (UUID).
  - `POST /api/v1/submissions/{id}/upload-urls` — issues a signed PUT URL via the configured `StorageBackend`; content-type + size validated server-side; deterministic object path.
  - `POST /api/v1/submissions/{id}/images` — register uploaded image.
  - `DELETE /api/v1/submissions/{id}/images/{image_id}` — remove image + call `StorageBackend.delete_object` (no-op for `noop`, real GCS delete for `gcs`).
  - `POST /api/v1/submissions/{id}/submit` — finalize after re-validating minimums.
- Migrations for `submissions`, `submission_images` (column `object_path`, not GCS-specific), `sessions_config`.
- GCS bucket CORS configuration is **deferred to handover** (only relevant once `STORAGE_BACKEND=gcs`).
- Upload page UI:
  - 4 session cards using a single `SessionUploader` component (count vs. min, status indicator, add/remove).
  - Special handling/UX for `shelf_void` minimum of **30** (e.g., progress bar, "23 / 30").
  - Multi-file picker, concurrent uploads (limit ~3 in flight), per-file progress + retry.
  - Submit button disabled until all minimums met; submit error surfaces the failing session.
- Optional but cheap: resumable draft — frontend remembers `submission_id` in `sessionStorage` so a reload doesn't lose state.

**Out of scope:**
- Image preview thumbnails generated server-side (use the local `File` object's data URL on the client; defer server thumbnails to v2).
- Object verification via GCS finalize event (client-reported success is acceptable for v1; called out in architecture §15).
- **Real GCS provisioning, IAM, lifecycle, and end-to-end testing against the real bucket** — owned by the data engineering team after handover. Our `GCSStorage` implementation is shipped tested against a fake (or unit-tested), but real-bucket integration is their responsibility.

**Exit criteria:**
- Full happy-path on a real phone: open LIFF → upload images across all 4 sessions including 30+ for `shelf_void` → submit → DB shows one `submissions` row in `submitted` status and N `submission_images` rows.
- Removing an image during draft deletes the GCS object.
- Refresh mid-flow restores the draft.
- Submit with any session below minimum returns a 409 with a useful payload, and the UI highlights the failing session.

**Risks / unknowns:**
- 30+ image upload UX on phones over 4G. Test with realistic image sizes (photo from camera). May need client-side resize before upload.
- LINE in-app browser file picker behavior (multi-select, camera access).

---

## Phase 4 — Pilot prep + 3–5 store pilot *(3–5 days build + ~1 week soak)*

**Goal:** run the platform with 3–5 real stores, collect feedback, fix what breaks.

**In scope (build):**
- Production-like environment promotion (separate from dev).
- Seed real pilot stores and `user_store_map` entries for pilot users.
- Per-store LIFF URLs with `storeId` param (or one LIFF + param strategy confirmed).
- Basic observability:
  - Request count + latency per route.
  - Signed-URL issuance count.
  - 5xx alert.
  - Daily count of submissions, comments, acks (log query or quick dashboard).
- Operator runbook (1 page): how to add a store, add a user-mapping, rotate an API key, find a submission by user/date.
- Pilot feedback channel (LINE OA group, shared sheet, or Linear/Issues project — TBD).

**In scope (soak ~1 week):**
- Daily triage of pilot feedback.
- Bug fixes shipped to pilot env.
- Track: false rejections, upload failures, slow uploads, store/shift misassignments.

**Exit criteria:**
- Pilot stores have used the system for at least 3 full operational days each.
- No P0/P1 bug open >24h.
- Submission success rate ≥ target (suggest 95%) over the soak period.
- Owner approval to proceed to full rollout.

**Risks / unknowns:**
- Real network conditions in stores (Wi-Fi vs. cellular).
- Camera-image sizes much larger than expected.

---

## Phase 5 — Full rollout + v1 close-out *(2–3 days)*

**Goal:** onboard remaining stores; close out v1.

**In scope:**
- Seed remaining stores + user mappings.
- Communications: LIFF URL distribution, how-to-use note in Thai.
- Final observability pass: confirm dashboards work at full traffic.
- v1 retro: what to keep, what to fix, what to feed into v2 planning.

**Exit criteria:**
- All in-scope stores live.
- Retro notes saved alongside the BRD/Architecture/Plan in `docs/`.
- A clear `v2 candidates` list (see roadmap below) handed to the owner.

---

## Cross-phase concerns (continuous)

- **Documentation:** keep BRD, Architecture, and this Plan in sync as scope shifts. Each phase ends with a one-line update to the open-questions / risks section if anything changed.
- **Secrets handling:** API keys, GCS SA JSON, LIFF channel ID — never in the repo. Phase 0 establishes the loading convention; later phases just consume it.
- **Reviews:** AI-assisted mode means owner reviews every PR before merge. Plan assumes ~1 hr review per non-trivial PR. Time estimates include this.
- **Pre-commit gates:** ruff/eslint + pytest/vitest run locally and in CI. Don't bypass.

---

## What we are explicitly deferring (v2 candidates)

Captured here so the team is aligned on what *isn't* in v1:

- Admin UI (stores, sessions, user mapping, API keys).
- Postgres migration.
- Read APIs (submissions, comments, acks).
- Reporting / dashboards over collected data.
- Server-side thumbnails / image processing.
- GCS finalize-event verification (replace client-reported success).
- Ack idempotency enforcement (if not added in P1).
- Comment edit/delete.
- English locale.
- Push notifications.

---

## Per-phase scope-cut levers *(if 2–3 weeks gets tight)*

If schedule slips, here is the order in which to cut without breaking the BRD:

1. **P3:** drop draft resumability — accept that a reload loses uploaded-but-unsubmitted state.
2. **P3:** drop image-delete during draft — user can only add until they submit.
3. **P4:** shrink pilot soak to 3 days instead of a week.
4. **P0:** skip CI; rely on local checks only (re-add post-launch).
5. **P2/P3:** Thai-only UI (already the default; flag if anyone proposes EN).

Things **not** to cut, even under pressure:
- LIFF token verification on every LIFF request.
- API-key auth on `/acknowledgements`.
- Server-side re-validation of session minimums on submit.
- HTTPS.
