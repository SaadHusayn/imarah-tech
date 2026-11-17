# Phase 0 — Foundation

**Goal:** a running skeleton where a company can sign up, log in, create users, and every later module plugs into ready-made auth, tenancy, permissions, files, audit, and UI shell. Ayaan gets a mock backend.

**Target:** Day 1–2 · **Branch:** `feature/phase-0-foundation`

## Scope

AUTH-01…06, ORG-01, ORG-03, X-01…05, CVI-07 (mock backend part), NFR-12, NFR-13.

## Tasks

### Repo & tooling
- [ ] `apps/api`: uv project (Python 3.12), FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, pydantic-settings, argon2-cffi, PyJWT, boto3, Pillow, APScheduler, WeasyPrint, Jinja2; dev: pytest, pytest-asyncio (if async), httpx, factory-boy, ruff, mypy.
- [ ] `apps/web`: Next.js (App Router, TS, src dir), Tailwind, shadcn/ui init, TanStack Query, Zustand, react-hook-form, zod, next-themes, lucide, openapi-typescript, openapi-fetch, Serwist, Vitest + RTL.
- [ ] `docker-compose.yml`: postgres:16, minio (+ bucket init), api, web. `.env.example` files.
- [ ] `.github/workflows/ci.yml` (api + web jobs).
- [ ] Root `Makefile` / scripts: `dev`, `test`, `migrate`, `seed`, `gen-api`.

### Backend core
- [ ] `core/config.py` (settings), `core/db.py` (engine, session dependency), `core/logging.py` (JSON + request id middleware), `core/errors.py` (DomainError → error body), `core/pagination.py`.
- [ ] `common/models.py`: Base, UUID PK, audit + archive mixins, tenant mixin.
- [ ] `common/repository.py`: `TenantRepository` (auto org filter, archive filter, pagination helpers).
- [ ] `common/audit.py`: `audit_logs` model + `record_audit()` helper.
- [ ] `core/security.py`: Argon2 hash/verify, JWT encode/decode, refresh token generation + hashing.
- [ ] `core/context.py`: `RequestContext` + `get_current_user`, `require_roles`, `require_project_access` (project part completed in Phase 1).
- [ ] `core/storage.py`: S3 client wrapper (put, presign, delete), image resize + thumbnail.
- [ ] `/healthz`, `/readyz`.

### Modules
- [ ] **orgs:** model + settings schema (`OrgSettings` with defaults) + `GET/PATCH /org`, `POST /org/logo`.
- [ ] **users:** model, `GET/POST /users`, `GET/PATCH /users/{id}`, reset password (temp password generator).
- [ ] **auth:** signup, login (rate-limit S), refresh with rotation + reuse detection, logout, change password, `must_change_password` enforcement middleware/dependency, `GET /me`, `PATCH /me/preferences`.
- [ ] **files:** `files` model, upload helper used by modules, `GET /files/{id}/url`.
- [ ] Migration `0001_platform` (organizations, users, refresh_tokens, files, audit_logs, notifications).
- [ ] Super-admin seed command.

### Frontend shell
- [ ] Next rewrites `/api/:path*` → `API_URL`.
- [ ] `lib/api`: generated types, fetch client with bearer + auto-refresh on 401, query client provider.
- [ ] `lib/auth`: token store (memory), bootstrap (`refresh` → `me`), middleware redirect on missing refresh cookie.
- [ ] Pages: `/signup`, `/login`, `/change-password`.
- [ ] `(app)/layout`: role-aware sidebar, topbar (project switcher placeholder, bell placeholder, theme toggle, user menu), responsive drawer on mobile.
- [ ] Shared components: `PageHeader`, `DataTable` (server pagination/sort/filter), `FormField` wrappers, `ConfirmDialog`, `FileUpload`, `EmptyState`, `StatusBadge`, money/date formatters (org tz, `Rs 25,000`).
- [ ] Settings pages: Organization (settings form + logo), Users (list, create → show temp password, edit, reset).
- [ ] PWA: manifest (name, icons, theme colour), Serwist app-shell caching, offline banner.
- [ ] `messages/en.json` + i18n helper.

### CV mock backend (for Ayaan)
- [ ] `apps/api/scripts/mock_cv_backend.py` — standalone FastAPI implementing `cv-spec-for-ayaan.md §6` with fixtures, validating payloads and logging received events.
- [ ] `docs/cv-fixtures/` — `workers.json`, sample photos, example request bodies.

### Tests
- [ ] Test infra: Postgres test DB, transaction-per-test, factories, auth helpers (`client_as(role)`).
- [ ] Auth: signup, login, wrong password, refresh rotation, reuse detection, forced change blocks other endpoints.
- [ ] Tenancy: org A cannot see org B users.
- [ ] Permissions: non-OA cannot manage users.

## Deliverables

- `docker compose up` → sign up → log in → create SM user → SM logs in → forced password change → sees empty dashboard shell.
- Mock CV backend runnable by Ayaan.

## Stretch (S/C)

AUTH-07 rate limiting · ORG-02 logo on header.
