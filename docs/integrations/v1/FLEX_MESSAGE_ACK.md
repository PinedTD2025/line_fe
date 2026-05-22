# Flex Message Acknowledgement API — Integration Guide

**Version:** 1.0
**Status:** Active (Phase 1)
**Audience:** External team building the LINE Flex Message + postback handler.

This endpoint logs *who clicked / when* every time a user taps the acknowledgement button you ship inside a LINE Flex Message. Write-only; we do not return user state.

---

## 1. Endpoint

```
POST /api/v1/acknowledgements
```

**Dev base URL (Phase 0–3, ngrok):** `https://staining-polymer-police.ngrok-free.dev`
*(The ngrok URL rotates whenever the dev laptop restarts ngrok; ask for the current URL before each integration session, or reserve a static ngrok subdomain.)*

**Future production base URL:** TBD at Phase 4 (pilot prep).

**OpenAPI / Swagger UI:** `GET /docs` and `GET /openapi.json` on the same host.

---

## 2. Authentication

API-key auth via the **`X-API-Key`** header. Keys are issued out-of-band — request one and store it in your team's secret manager.

| Header | Required | Example |
|---|---|---|
| `X-API-Key` | yes | `prod_a1b2c3d4...` (32+ chars, opaque) |
| `Content-Type` | yes | `application/json` |

**Failure modes:**
- Missing header → `401`
- Wrong key → `401`
- Inactive key → `401`

We log the key id (never the raw key) on every successful call.

---

## 3. Request

```json
{
  "line_user_id": "U1234567890abcdef...",
  "button_id": "ack_promo_2026_05",
  "context": { "campaign": "may", "variant": "A" },
  "client_timestamp": "2026-05-22T10:15:00+07:00"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `line_user_id` | string | yes | The LINE `userId` from the postback. 1–128 chars. |
| `button_id` | string | no | Stable identifier for the button in your Flex Message (e.g., campaign + variant). Up to 128 chars. Optional but **strongly recommended** — without it idempotent replay won't dedupe. |
| `context` | object | no | Free-form JSON metadata. We store it verbatim. |
| `client_timestamp` | RFC 3339 / ISO 8601 with timezone | yes | When the user clicked. Used together with `line_user_id` + `button_id` as the idempotency key. |

---

## 4. Response

### Success — `201 Created`

```json
{ "ack_id": 42 }
```

### Idempotent replay — `200 OK`

If you resend the exact same `(line_user_id, button_id, client_timestamp)` triple, you'll get **`200`** with the **same `ack_id`** as the original. No duplicate row is created. (`button_id = null` rows are not deduped — every call creates a new row.)

```json
{ "ack_id": 42 }
```

### Error envelope (`401` / `422`)

All non-2xx responses share this shape:

```json
{
  "error": {
    "code": "UNAUTHORIZED",
    "message": "missing X-API-Key header",
    "details": {}
  }
}
```

Common codes:
- `UNAUTHORIZED` (401) — bad/missing/inactive key
- `UNPROCESSABLE` (422) — request body fails validation
- `ERROR` (500) — anything else (please report)

---

## 5. Sample `curl`

```bash
curl -X POST https://staining-polymer-police.ngrok-free.dev/api/v1/acknowledgements \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your-api-key>" \
  -d '{
    "line_user_id": "U1234567890abcdef1234567890abcdef",
    "button_id": "ack_promo_2026_05",
    "context": {"campaign": "may", "variant": "A"},
    "client_timestamp": "2026-05-22T10:15:00+07:00"
  }'
```

Expected: `201` with `{"ack_id": <int>}`.

---

## 6. How to wire this from a LINE Flex Message

LINE Flex Message actions support only `uri` and `postback` — neither can `POST` directly. Two patterns get you from "user tapped the button" to a row in our table. Pick one.

### Pattern A — `uri` action → LIFF `/ack` page → `POST /acknowledgements/liff`

**Use this when:** your Flex Message is sent into LINE chats (1-on-1, group, room) and you want the user to land on a confirmation screen. No bot/webhook handler required.

**Flex JSON** (per-store URI built by whatever generates the Flex):

```json
{
  "type": "button",
  "style": "primary",
  "action": {
    "type": "uri",
    "label": "Acknowledge",
    "uri": "https://liff.line.me/<LIFF_ID>/ack?storeId=ST001&buttonId=promo_2026_05"
  }
}
```

**What happens when the user taps:**
1. LINE opens our LIFF page at `/ack?storeId=ST001&buttonId=promo_2026_05`.
2. The page calls `liff.init()`, reads the LIFF ID token + chat context (`liff.getContext()` → `{type:'group', groupId:'C…'}`).
3. It POSTs to `https://<host>/api/v1/acknowledgements/liff` with:
   - `Authorization: Bearer <LIFF ID token>` (no API key)
   - Body: `{ button_id, client_timestamp, context: { store_id, chat_type, chat_id } }`
4. Backend verifies the token against LINE's `https://api.line.me/oauth2/v2.1/verify` (with our `LIFF_CHANNEL_ID`), takes `sub` as `line_user_id`, writes the row, returns `201 { ack_id }`.
5. LIFF page shows "Acknowledged" and (optionally) calls `liff.closeWindow()`.

**Constraint:** the channel id of the `<LIFF_ID>` in the URI **must equal** the `LIFF_CHANNEL_ID` configured server-side — otherwise verification fails with `aud` mismatch.

### Pattern B — `postback` action → your bot webhook → `POST /acknowledgements`

**Use this when:** you already have a bot processing LINE webhook events, or you don't want to land the user on a page.

**Flex JSON**:

```json
{
  "type": "button",
  "style": "primary",
  "action": {
    "type": "postback",
    "label": "Acknowledge",
    "data": "ack:promo_2026_05",
    "displayText": "Acknowledged"
  }
}
```

When LINE delivers the postback webhook to your server, extract:
- `events[].source.userId` → `line_user_id`
- `events[].postback.data` → parse to derive `button_id`
- `events[].timestamp` (epoch millis) → convert to RFC 3339 → `client_timestamp`

Then call **`POST /api/v1/acknowledgements`** with `X-API-Key`. Recommended: send `events[].timestamp` verbatim (converted to RFC 3339 with `+07:00`) so webhook retries hit idempotency naturally.

---

## 7. Operational notes

- **Idempotency.** If your webhook delivery infra retries, we'll see the same `(user, button, ts)` triple and return the original `ack_id`. **Always include `button_id`** to take advantage of this.
- **Server time vs client time.** We persist *both* — `client_timestamp` from the payload and `server_timestamp` set when the request lands.
- **No read API in v1.** You can't query `/acknowledgements/<id>` or list acks. If you need that, we'll add it in v2; flag the use case.
- **Rate limits.** None enforced in v1, but please don't fire bursts >50/s. We'll add limits in v2 if needed.

---

## 8. Test via LINE Flex Message Simulator

1. Open the Flex Message Simulator: <https://developers.line.biz/flex-simulator/>
2. Paste your Flex JSON with the postback action above.
3. Click the button → the simulator emits the postback shape your real bot will receive.
4. Have your postback handler running locally; verify it calls our `/api/v1/acknowledgements` with the right headers.
5. Check our DB or `GET /openapi.json` plus `/docs` to confirm the response shape.

---

## 9. Contact

- Endpoint owner: Pined Laohapiengsak (<pined.lao@tdshop.io>)
- Source: this repository, branch `dev`
- Spec refs: BRD §4.3, Architecture §5.2
