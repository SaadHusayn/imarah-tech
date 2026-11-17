# Phase 0 — Foundation

**Goal:** a running skeleton where a company can sign up, log in, create users, and every later module plugs into ready-made auth, tenancy, permissions, files, audit, and UI shell. Ayaan gets a mock backend.

**Target:** Day 1–2 · **Branch:** `feature/phase-0-foundation` · **Status:** ✅ done (2026-11-17), see verification log below

## Scope

AUTH-01…06, ORG-01, ORG-03, X-01…05, CVI-07 (mock backend part), NFR-12, NFR-13.

## Tasks

### Repo & tooling
- [x] `apps/api`: Python ≥3.12, FastAPI, SQLAlchemy 2.1, Alembic, Pydantic v2, pydantic-settings, argon2-cffi, PyJWT, boto3, Pillow; dev: pytest, httpx, ruff, mypy. *(venv + pip instead of uv — D-036; APScheduler/WeasyPrint deferred to the phases that use them)*
- [x] `apps/web`: Next.js 16 (App Router, TS, src dir), Tailwind 4, shadcn/ui (Base UI), TanStack Query, Zustand, react-hook-form, zod, next-themes, lucide, openapi-typescript, openapi-fetch, Vitest + RTL. *(npm instead of pnpm; hand-written SW instead of Serwist; custom `t()` instead of next-intl — D-036/D-037)*
- [x] `docker-compose.yml`: postgres:16, **RustFS** S3 storage (MinIO images unavailable — D-039), api, web (`--profile full`). `.env.example` files.
- [x] `.github/workflows/ci.yml` (api + web jobs). *Not yet run on GitHub — no remote configured.*
- [x] Root `Makefile`: `infra`, `setup`, `migrate`, `migration`, `api`, `web`, `test`, `lint`, `gen-api`, `mock-cv`, `superadmin`.

### Backend core
- [x] `core/config.py` (settings + production safety checks: no default secrets, JWT secret ≥ 32 bytes, secure cookies), `core/db.py`, `core/logging.py` (JSON + request id + security headers), `core/errors.py` (error envelope), `core/pagination.py`.
- [x] `common/models.py`: Base with naming convention, UUID PK, audit + archive + tenant mixins.
- [x] `common/repository.py`: `TenantRepository` (org filter, archive filter, pagination, add/archive).
- [x] `common/audit.py`: `audit_logs` + `record_audit()`.
- [x] `core/security.py`: Argon2id, JWT access tokens, opaque refresh tokens (hashed), temp passwords.
- [x] Auth dependencies (`modules/auth/deps.py`): `get_current_user[_allow_pending]`, `require_org_user`, `require_roles`. *`require_project_access` → Phase 1 (needs projects).*
- [x] `core/storage.py`: S3 wrapper (put/get/delete/presign, browser-facing presign endpoint), in-memory fake for tests; `core/images.py`: verify, EXIF-rotate, strip metadata, resize ≤1600 px, 320 px thumbnail.
- [x] `/healthz`, `/readyz`.

### Modules
- [x] **orgs:** model + `OrgSettings` (validated, deep-merge PATCH) + `GET/PATCH /org`, `POST /org/logo`.
- [x] **users:** `GET/POST /users`, `GET/PATCH /users/{id}`, reset password; guards: last active admin, no self-deactivate/demote, contractor role not assignable here; role/status changes audited; deactivation revokes sessions.
- [x] **auth:** signup, login (timing-equalised), refresh with rotation + reuse detection (family revoke), logout, change password (revokes all sessions, issues new pair), `must_change_password` enforcement, `GET /me`, `PATCH /me/preferences`.
- [x] **files:** `files` model, `save_upload()` (type/size validation, image normalisation), `GET /files/{id}/url` (tenant-scoped; entity-scoped later).
- [x] Migration `0001_platform_base` (+ extensions; org↔files FK cycle handled). Upgrade/downgrade round-trip and `alembic check` (no drift) verified.
- [x] Super-admin seed command (`make superadmin`).

### Frontend shell
- [x] Next rewrites `/api/:path*` → `API_URL`; security headers; SW headers.
- [x] `lib/api`: generated types (`npm run gen:api`, no server needed), fetch client with bearer + single-flight refresh + retry on 401, `ApiError` with field errors.
- [x] `lib/auth`: in-memory token store, bootstrap via `/auth/refresh`. *Client-side guard instead of middleware (D-037).*
- [x] Pages: `/signup`, `/login` (safe `?next=`), `/change-password` (forced + voluntary), `/offline`.
- [x] `(app)/layout`: role-aware sidebar, mobile drawer, topbar (theme toggle, user menu). *Project switcher + notifications bell arrive with Phases 1 / 6.*
- [x] Shared components: `PageHeader`, `DataTable` (server pagination), `FormField`, `NativeSelect`, `EmptyState`, `CopySecret`, `OfflineBanner`, formatters (org tz, `Rs 25,000`).
- [x] Settings pages: Organization (company, logo, work week & shift, payroll/attendance rules; read-only for non-admins), Users (search/filter, create → temp password shown once, edit, activate/deactivate, reset password).
- [x] PWA: manifest, icons, app-shell service worker (API never cached), offline page + banner.
- [x] `messages/en.json` + typed `t()`.

### CV mock backend (for Ayaan)
- [x] `apps/api/scripts/mock_cv_backend.py` — implements `cv-spec-for-ayaan.md §6` using the same Pydantic contract the real API will use (`modules/integrations_cv/schemas.py`).
- [x] `docs/cv-fixtures/` — `workers.json`, example request bodies, README (photos are local-only, git-ignored).

### Tests
- [x] Test infra: real Postgres test DB built by running migrations; transaction-per-test with savepoints; in-memory storage; `signup()` / `make_user()` helpers.
- [x] Auth: signup, duplicate (case-insensitive), weak password, login ok/bad/unknown, missing/invalid token, refresh rotation, reuse detection, logout revocation, change password, preferences.
- [x] Users: create → forced change → access; contractor role rejected; SM/VW forbidden; filters; self-protection; deactivation blocks token + login; role change immediate; reset password.
- [x] Org: defaults, deep-merge, 5 invalid-settings cases, admin-only write, logo resize/PNG, non-image rejected.
- [x] Tenancy: users, org, files isolated (cross-org → 404).
- [x] Web: formatters (tz), i18n, password rules (mirror backend), API error mapping.

## Verification log (2026-11-17)

| Check | Result |
|---|---|
| `ruff check`, `ruff format --check`, `mypy app` | ✅ clean |
| `pytest` (real Postgres) | ✅ 32 passed, 0 warnings |
| Alembic upgrade → downgrade → upgrade, `alembic check` | ✅ no drift |
| Web `eslint`, `tsc`, `vitest` | ✅ clean, 13 passed |
| `next build` (production) | ✅ all routes prerendered |
| E2E through Next proxy (signup → refresh cookie first-party → create SM → SM forced change → SM 403 on /users → logo upload to RustFS → presigned fetch → settings patch → logout → refresh 401; pages + PWA assets 200) | ✅ |
| Mock CV backend (401 no key, config, workers, attendance accept → duplicate, heartbeat 204, safety multipart 201, invalid 422) | ✅ |
| Super-admin seed + login, 403 on org endpoints | ✅ |
| Visual click-through in a browser | ⏳ to do by Saad |

## Deliverables

- [x] `make infra && make migrate && make api` + `make web` → sign up → log in → create SM user → SM logs in → forced password change → sees dashboard shell.
- [x] Mock CV backend runnable by Ayaan (`make mock-cv`).

## Stretch (S/C)

- [ ] AUTH-07 login rate limiting — deferred to Phase 7 hardening.
- [x] ORG-02 logo in header (sidebar brand) — done. Logo on PDFs comes with Phase 2.
