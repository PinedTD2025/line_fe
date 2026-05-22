# LINE Image Upload Platform

Web application accessible via LINE LIFF for store/branch staff to submit:

1. **Multi-session image uploads** — 4 fixed sessions per BRD: `store_audit_log`, `shelf_void` (≥30 images), `manpower`, `cafe_document`.
2. **Free-text comments** — tied to store/date/shift.
3. **Acknowledgement API** — backend-only endpoint consumed by an external LINE Flex Message button system.

## Quickstart

Full local-dev setup lives in [`docs/local-dev/v1/LOCAL_DEV.md`](docs/local-dev/v1/LOCAL_DEV.md) (Mode B: laptop + ngrok + real LINE).

## Key documents

- [`CLAUDE.md`](CLAUDE.md) — working agreement (spec-driven, test-driven, venv-required, change-logging)
- [`docs/brd/v1/BRD.md`](docs/brd/v1/BRD.md) — business requirements
- [`docs/architecture/v1/ARCHITECTURE.md`](docs/architecture/v1/ARCHITECTURE.md) — technical design
- [`docs/development-plan/v1/DEVELOPMENT_PLAN.md`](docs/development-plan/v1/DEVELOPMENT_PLAN.md) — phased delivery plan
- [`docs/development-plan/v1/PHASE_0_TASKS.md`](docs/development-plan/v1/PHASE_0_TASKS.md) — current phase task tracker
- [`CHANGELOG.md`](CHANGELOG.md) — every change

## Stack

React + Vite + TypeScript (frontend) · Python FastAPI (backend) · SQLite for MVP · Pluggable storage backend (`noop` default, `gcs` at handover)
