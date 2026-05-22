# CLAUDE.md — Working Agreement for This Repository

This file governs how Claude (and any AI-assisted contributor) works in this repo. Read it before doing anything. The user is the driver; you are the implementer. Every decision must be traceable to a written spec, every change must be tested first, and every change must be logged.

---

## 1. The three non-negotiable principles

### 1.1 Spec-driven development
- **Nothing gets built without a spec.** The authoritative specs are:
  - Business: [`docs/brd/v1/BRD.md`](docs/brd/v1/BRD.md)
  - Technical: [`docs/architecture/v1/ARCHITECTURE.md`](docs/architecture/v1/ARCHITECTURE.md)
  - Schedule / scope: [`docs/development-plan/v1/DEVELOPMENT_PLAN.md`](docs/development-plan/v1/DEVELOPMENT_PLAN.md)
- Before you implement anything, identify the section of the spec it implements. If the spec is silent or ambiguous, **stop and ask the user** — do not invent requirements.
- If the user asks for something the specs don't cover, you must:
  1. Confirm the change with the user.
  2. **Update the relevant spec document first** (BRD → Architecture → Plan, in that order of authority).
  3. Then implement.
- The reverse is also true: **never let code drift ahead of the specs**. If implementation reveals a needed change, update the spec in the same PR.

### 1.2 Test-driven development (TDD)
- **Tests are written first**, before the implementation they cover. Red → green → refactor.
- Workflow for every feature or bug fix:
  1. Write the failing test(s). Show the user the failure if asked.
  2. Implement the minimum code to make them pass.
  3. Refactor only with the safety net of passing tests.
- Layered test responsibilities (per architecture §14):
  - **Unit:** domain rules (shift derivation, store resolver, session validator, GCS path builder).
  - **Integration:** API routes against a real SQLite + fake-gcs-server; LIFF verify mocked.
  - **Frontend:** Vitest + React Testing Library for component behavior; LIFF SDK mocked.
- **No untested code is "done."** A merged PR without tests is a violation of this agreement.
- Coverage is not a goal in itself, but every public function / route / non-trivial branch must have at least one test that would fail if the behavior regressed.

### 1.3 Virtual environment is mandatory
- **Python backend:** every command (install, run, test, alembic, lint) must execute inside the project's virtual environment. Never use the system Python.
  - Create once: `python3.11 -m venv backend/.venv`
  - Activate before every session: `source backend/.venv/bin/activate`
  - All `pip install`, `pytest`, `uvicorn`, `alembic`, `ruff` commands assume the venv is active.
  - If a command appears to succeed but you suspect it ran against system Python, stop and re-check. Common red flag: `which python` doesn't point inside `backend/.venv/bin/`.
- **Frontend:** dependencies are isolated to `frontend/node_modules/`. Use the project's package manager consistently (decided in Phase 0). Do not install global Node packages.
- **Never commit** `backend/.venv/`, `frontend/node_modules/`, `__pycache__/`, `.pytest_cache/`, `dist/`, or any local DB files. `.gitignore` enforces this; do not bypass it.

---

## 2. Change logging is mandatory

Every substantive change must be logged in two places:

### 2.1 `CHANGELOG.md` (repo root)
- One entry per logical change (feature, fix, refactor, doc update).
- Format follows Keep-a-Changelog conventions: `### Added / Changed / Fixed / Removed / Docs`.
- Each entry: one-line summary, link to the PR or commit, reference to the spec section it implements (e.g., "implements BRD §4.1 / Architecture §5.1").
- Update `CHANGELOG.md` **in the same PR** as the change. A PR without a changelog entry is incomplete.

### 2.2 Commit messages
- Imperative, concise subject (≤72 chars). Body explains the *why*, references spec sections, and lists tests added.
- Example:
  ```
  Add POST /api/v1/acknowledgements with API-key auth

  Implements BRD §4.3 and Architecture §5.2. The endpoint persists
  who/when click events from the external LINE Flex Message system.

  Tests:
  - tests/api/test_acknowledgements.py: missing key 401, valid key 201,
    inactive key 401, malformed body 422.
  ```
- One change = one commit when possible. Never bundle unrelated changes.

---

## 3. Doc-sync rule

When you change anything that's described in a spec, you must update every doc that references it — **in the same PR as the code change**, not as a follow-up.

| If you change… | Update at minimum |
|---|---|
| A session key, label, or min-count | BRD §4.1, BRD §7, Architecture §6, seed/migration files |
| An API contract (path, payload, status) | Architecture §5, BRD §4.3 (if ack), OpenAPI |
| A data model (table, column, index) | Architecture §6, migration file, BRD §7 if logical model is affected |
| A domain rule (shift, store resolution, session completeness) | Architecture §7, tests, BRD §4.1 if user-visible |
| Tech stack, hosting, or env var | Architecture §3, §9, §12; Development Plan if it shifts a phase |
| Phase scope or sequence | Development Plan v1 |

If you find a doc-vs-code mismatch you didn't cause, **flag it to the user** before silently fixing it — drift usually has a reason.

---

## 4. Project shape (quick reference, not authoritative)

> Authoritative layout lives in Architecture §10. This is just a pointer.

```
line_image_upload/
├── CLAUDE.md                ← this file
├── CHANGELOG.md             ← every change goes here
├── README.md
├── backend/                 ← FastAPI app, SQLAlchemy, Alembic, pytest
│   ├── .venv/               ← virtual env (gitignored)
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/
│   ├── app/
│   └── tests/
├── frontend/                ← React + Vite + TS, Vitest
│   ├── node_modules/        ← gitignored
│   ├── package.json
│   └── src/
└── docs/
    ├── brd/v1/BRD.md
    ├── architecture/v1/ARCHITECTURE.md
    └── development-plan/v1/DEVELOPMENT_PLAN.md
```

---

## 5. Tech stack (frozen for v1)

Do not change these without a spec update.

- **Frontend:** React 18 + Vite + TypeScript, `@line/liff` SDK.
- **Backend:** Python 3.11+, FastAPI, uvicorn, SQLAlchemy 2.x, Alembic, Pydantic v2.
- **Database:** SQLite for MVP; schema portable to Postgres.
- **Object storage:** Google Cloud Storage with V4 signed PUT URLs.
- **Testing:** `pytest` + `httpx.AsyncClient` (backend); Vitest + React Testing Library (frontend).
- **Lint/format:** `ruff` (Python); `eslint` + `prettier` (frontend).
- **Timezone for all shift/date logic:** `Asia/Bangkok` (UTC stored).

---

## 6. Working session checklist

Before you start writing any code in a session, confirm:

- [ ] The change has a spec section. If not, update the spec first.
- [ ] Backend venv is active (`which python` shows `backend/.venv/bin/python`).
- [ ] Failing tests are written before implementation.
- [ ] The change list for this PR includes the related doc and `CHANGELOG.md` updates.
- [ ] Tests pass locally (`pytest` for backend, `vitest run` for frontend).
- [ ] Lint passes (`ruff check`, `eslint .`).

Before you tell the user "done":

- [ ] All tests green.
- [ ] Specs updated where they needed to be.
- [ ] `CHANGELOG.md` entry added.
- [ ] Commit message references the spec section.

---

## 7. What to do when things are unclear

- **Ambiguous spec:** ask the user; do not guess. Once resolved, update the spec.
- **Conflict between docs:** treat BRD as authoritative for business intent, Architecture as authoritative for technical implementation, Plan as authoritative for sequencing. Flag the conflict so it can be resolved in one of the docs.
- **Pressure to skip tests or skip venv:** refuse politely and reference this file. These rules exist precisely so that pressure doesn't erode the foundation.
- **Pressure to skip the changelog or doc update:** same — refuse and reference this file.

---

## 8. Out of scope for AI-assisted contributions (v1)

- Pushing branches, force-pushing, deleting branches, or merging PRs without the user's explicit per-action approval.
- Modifying `.git/`, `.gitignore`, or any secrets file without explicit instruction.
- Introducing new dependencies without confirming with the user (lockfile churn is expensive).
- Changing the tech stack, hosting target, or deployment topology.
- Touching production data or production credentials.

---

## 9. Version

This working agreement is v1.0, tied to BRD v1 / Architecture v1 / Development Plan v1.
When the platform moves to v2, this file gets a corresponding update — the rules above (spec-driven, test-driven, venv, change logging, doc sync) carry forward unchanged.
