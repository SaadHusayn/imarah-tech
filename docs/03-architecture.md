# 03 — Architecture

| | |
|---|---|
| **Status** | Draft v0.1 |
| **Based on** | ADR-001 (stack), `02-requirements.md`, `cv-spec-for-ayaan.md` |

---

## 1. System context

```
                ┌────────────────────┐
  Org Admin ───►│                    │
  Site Manager ►│   Imarah.Tech PWA  │◄──── CV service (site laptop, Ayaan)
  Contractor ──►│   (Module 2 +      │       pushes attendance / safety events
  Viewer ──────►│    platform base)  │
                └─────────┬──────────┘
                          │ later
              Module 1 AI service, Module 3 IoT, Module 4 geo
```

## 2. Containers

```
 Browser / installed PWA
   │  HTTPS  (same origin)
   ▼
┌──────────────────────────┐   rewrite /api/*   ┌──────────────────────────────┐
│ web — Next.js (Vercel)   │ ─────────────────► │ api — FastAPI (Render)       │
│ UI only, App Router,     │                    │ modular monolith             │
│ Serwist service worker   │                    │ + APScheduler jobs           │
└──────────────────────────┘                    │ + WeasyPrint PDFs            │
                                                └───┬──────────────┬───────────┘
                         CV service (edge) ─HTTPS──►│              │ S3 API
                         X-API-Key                  │ SQL          ▼
                                                ┌───▼──────────┐ ┌──────────────────┐
                                                │ PostgreSQL   │ │ Object storage   │
                                                │ (Supabase)   │ │ (Supabase/RustFS)│
                                                └──────────────┘ └──────────────────┘
```

| Container | Tech | Responsibility |
|---|---|---|
| **web** | Next.js + TS | Screens, forms, client-side state, PWA shell. No business logic, no DB access. |
| **api** | FastAPI | All business logic, auth, authorization, validation, jobs, PDFs, CV ingestion. |
| **db** | PostgreSQL 16 | System of record. Constraints enforce critical rules. |
| **storage** | S3-compatible | Photos, documents, snapshots, logos. |
| **cv** | Python (Ayaan) | Recognition + PPE; talks to api only via CV endpoints. |

---

## 3. Repository layout

```
imarah-tech/
├── apps/
│   ├── api/
│   │   ├── pyproject.toml
│   │   ├── alembic.ini
│   │   ├── migrations/                # Alembic versions
│   │   ├── app/
│   │   │   ├── main.py                # app factory, routers, middleware
│   │   │   ├── core/                  # config, db session, security, errors, logging, storage, pagination
│   │   │   ├── common/                # base models (mixins), base repository (tenant scoped), audit, enums
│   │   │   ├── jobs/                  # scheduler + job definitions
│   │   │   ├── templates/pdf/         # Jinja2 HTML templates for PDFs
│   │   │   └── modules/
│   │   │       ├── auth/              # each module: models.py schemas.py repository.py service.py router.py deps.py
│   │   │       ├── orgs/
│   │   │       ├── users/
│   │   │       ├── projects/          # projects, members, milestones, tasks, ppe requirements
│   │   │       ├── contractors/       # contractors, contracts, payments
│   │   │       ├── workforce/         # workers, wage history, assignments
│   │   │       ├── attendance/
│   │   │       ├── payroll/
│   │   │       ├── insurance/
│   │   │       ├── materials/
│   │   │       ├── progress/          # progress updates, DPR
│   │   │       ├── safety/            # violations, incidents
│   │   │       ├── reports/
│   │   │       ├── notifications/
│   │   │       ├── files/
│   │   │       └── integrations_cv/   # devices, api keys, ingestion
│   │   ├── scripts/                   # seed_demo.py, mock_cv.py, backup.sh
│   │   └── tests/                     # mirrors modules/; conftest with test DB + factories
│   └── web/
│       ├── package.json
│       ├── next.config.ts             # rewrites /api → API_URL, Serwist
│       ├── src/
│       │   ├── app/
│       │   │   ├── (auth)/login, signup, change-password
│       │   │   ├── (app)/layout.tsx   # sidebar + topbar + auth guard
│       │   │   ├── (app)/dashboard
│       │   │   ├── (app)/projects/[projectId]/{overview,attendance,workers,payroll,materials,progress,dpr,safety,insurance,reports}
│       │   │   ├── (app)/workers, contractors, materials, reports, settings, users, notifications
│       │   │   └── manifest.ts, sw.ts
│       │   ├── components/ui/         # shadcn
│       │   ├── components/            # shared app components (DataTable, PageHeader, FileUpload…)
│       │   ├── features/<module>/     # module-specific components, hooks, forms
│       │   ├── lib/api/               # generated OpenAPI types + fetch client + query keys
│       │   ├── lib/auth/              # token store, refresh logic
│       │   ├── messages/en.json       # i18n strings
│       │   └── styles/
│       └── tests/
├── services/cv/                       # Ayaan (own README)
├── docs/
├── docker-compose.yml                 # postgres, storage (RustFS), api, web
├── .github/workflows/ci.yml
└── .env.example
```

---

## 4. Backend design

### 4.1 Layering (per module)

```
router.py      HTTP: parse/validate (Pydantic), call service, map to response. No SQL.
deps.py        FastAPI dependencies: current user, permission checks, project access.
service.py     Business rules, transactions, calls own repository + other modules' services.
repository.py  SQLAlchemy queries; always tenant-scoped.
models.py      SQLAlchemy ORM models.
schemas.py     Pydantic request/response DTOs.
```

**Dependency rules**
- Router → service → repository → models. Never skip layers.
- A module **must not** import another module's repository or models for writes; it calls the other module's **service** (e.g. payroll calls `attendance.service.get_period_records`).
- Read-heavy reports may use dedicated read queries in `reports/` (documented exception).
- `core/` and `common/` depend on nothing in `modules/`.

### 4.2 Multi-tenancy

- JWT carries `org_id`. A request-scoped **`RequestContext`** holds `user_id`, `org_id`, `role`, `project_ids` (for SM/VW/CT).
- **`TenantRepository` base class** adds `WHERE organization_id = :org_id` to every select/update/delete and sets `organization_id` on insert. Repositories never accept org_id from request bodies.
- Unique constraints include `organization_id` (e.g. `(organization_id, cnic)`, `(organization_id, code)`).
- Cross-tenant / out-of-scope access returns **404** (don't leak existence).
- **Test suite** `tests/tenancy/` creates two orgs and asserts isolation on every list/detail endpoint (NFR-02).

### 4.3 Authentication

```
POST /auth/login ──► verify Argon2 hash ──► access JWT (15 min, body) + refresh token (7 d, httpOnly cookie)
                                              │
UI keeps access token in memory (Zustand)     │ cookie: HttpOnly, Secure (prod), SameSite=Lax,
                                              │         Path=/api/v1/auth
on 401 / page load ──► POST /auth/refresh ──► rotate: old refresh revoked, new pair issued
                                              (reuse of revoked token ⇒ revoke whole family)
POST /auth/logout ──► revoke refresh, clear cookie
```

- Refresh tokens stored **hashed** in `refresh_tokens` table (family id, expires, revoked_at).
- Access JWT claims: `sub`, `org`, `role`, `mcp` (must change password), `exp`, `iat`, `jti`.
- `must_change_password` → API rejects every endpoint except change-password / logout / me.
- Same-origin via Next.js rewrite ⇒ refresh cookie is first-party; no CORS needed for browser traffic.

### 4.4 Authorization

- **Role check** dependency: `require_roles(OA, SM)`.
- **Project scope** dependency: `require_project_access(project_id, write=True)` — OA always; SM/VW if member (VW never write); CT if has contract on project.
- **Ownership** checks in services for CT (e.g. worker.contractor_id == ctx.contractor_id).
- **Field filtering** for VW (hide CNIC, phone, wages) via separate response schemas.
- Permission matrix in `02-requirements.md §3` is the source of truth; tests cover each role on key endpoints.

### 4.5 CV device auth

- `X-API-Key: cvk_<prefix>_<secret>`. Lookup by prefix, verify hash (SHA-256 + server pepper). Device bound to org + project list. Separate dependency `current_cv_device`; CV endpoints never accept user JWTs and vice versa.

### 4.6 Files

- Upload: multipart to api → validate type/size → store at `org/{org_id}/{kind}/{yyyy}/{mm}/{uuid}.{ext}` → `files` row (id, key, mime, size, uploaded_by). Entities reference `file_id`.
- Download: api returns **short-lived presigned URL** (5 min) after permission check. Bucket is private.
- Images resized server-side to max 1600 px + thumbnail 320 px (Pillow).

### 4.7 Background jobs (in-process asyncio loop)

Implemented as one loop in the API process (every `BACKGROUND_JOBS_INTERVAL_MINUTES`, default 15): CV end-of-day close + all notification scans; each is idempotent, so the schedule below is a target, not a guarantee (D-051, D-055).

| Job | Schedule (org tz) | Idempotent? |
|---|---|---|
| `attendance_close_day` — compute CV statuses + absents (BR-ATT-5) | 23:59 daily | Yes (skips manual rows, re-runnable per date) |
| `insurance_expiry_scan` → notifications | 07:00 daily | Yes (one notification per policy per state) |
| `low_stock_scan` | hourly | Yes |
| `overdue_tasks_scan`, `missing_dpr_scan` | 08:00 daily | Yes |
| `camera_offline_check` | every 5 min | Yes |
| `snapshot_retention_cleanup` | 03:00 daily | Yes |

**Free-tier caveat:** Render free instances **sleep**, so in-process schedules can be missed. Mitigations: (1) every job is idempotent and accepts a date; (2) on startup, run catch-up for missed days; (3) protected endpoint `POST /internal/jobs/{name}/run` (secret header) called by a free external cron (e.g. cron-job.org) — also wakes the service.

### 4.8 PDFs

Jinja2 HTML templates + shared print CSS (org logo, header/footer, page numbers) → WeasyPrint → streamed response. Generated on demand, not stored.

### 4.9 Errors & conventions

- Error body: `{ "error": { "code", "message", "details" } }`; domain errors (e.g. `ATTENDANCE_LOCKED`, `STOCK_NEGATIVE`) raised in services, mapped centrally.
- Pagination: `?page=&page_size=` (max 100) → `{ items, total, page, page_size }`.
- Timestamps UTC ISO-8601; dates as `YYYY-MM-DD`; money as string decimals `"25000.00"`.
- IDs: UUID v4 (server-generated; CV `event_id` client-generated).
- Full contract in `05-api-contract.md`.

### 4.10 Audit

- Mixins: `created_at/by`, `updated_at/by`, `archived_at/by` on all tenant tables.
- `audit_logs` (org, actor, entity_type, entity_id, action, before JSONB, after JSONB, reason, at) written by services for sensitive actions (X-02).

---

## 5. Frontend design

- **App Router** with route groups `(auth)` and `(app)`. `(app)/layout.tsx` = sidebar (role-aware menu), topbar (project switcher, notifications bell, theme toggle, user menu).
- **Rendering:** data screens are client components using TanStack Query; server components only for static shells/layouts. Keeps auth simple (token in memory).
- **Auth guard:** Next middleware redirects to `/login` if refresh cookie absent; client bootstraps with `/auth/refresh` → `/me`; forced-change redirect when `must_change_password`.
- **API client:** `openapi-typescript` generates types from api `/openapi.json`; `openapi-fetch` wrapper injects bearer token, retries once after refresh on 401. Script `pnpm gen:api`.
- **Forms:** react-hook-form + zod; server validation errors mapped onto fields.
- **Tables:** shared `<DataTable>` (TanStack Table) with server pagination/sort/filter.
- **Mobile-first screens:** attendance sheet, DPR, violation review, material transaction — large tap targets, sticky save bar.
- **PWA:** Serwist — web manifest, app-shell + static asset caching, network-only for `/api`, offline banner.
- **i18n:** strings in `messages/en.json`.
- **Theming:** shadcn CSS variables, `next-themes` for light/dark.

---

## 6. Environments & configuration

| Env | web | api | db | storage |
|---|---|---|---|---|
| **local** | `npm run dev` or compose (:3000) | uvicorn reload or compose (:8000) | Postgres container (:5432) | RustFS container (:9000) |
| **test** (CI) | build + lint + vitest | pytest | Postgres service container | in-memory storage fake |
| **hosted** | Vercel | Render (Docker) | Supabase Postgres (pooler URL for app, direct URL for migrations) | Supabase Storage (S3) |

**api env vars:** `DATABASE_URL`, `DATABASE_URL_DIRECT`, `JWT_SECRET`, `JWT_ACCESS_TTL`, `JWT_REFRESH_TTL`, `API_KEY_PEPPER`, `S3_ENDPOINT`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `CORS_ORIGINS`, `COOKIE_SECURE`, `JOBS_ENABLED`, `INTERNAL_JOBS_SECRET`, `LOG_LEVEL`, `SUPERADMIN_EMAIL`, `SUPERADMIN_PASSWORD` (seed only).
**web env vars:** `API_URL` (server-side, used by rewrites), `NEXT_PUBLIC_APP_NAME`.

---

## 7. Deployment

```
GitHub (main) ──CI──► tests pass
   ├─► Vercel: builds apps/web (root dir apps/web)
   └─► Render: builds apps/api Dockerfile → runs `alembic upgrade head` → uvicorn
Supabase: Postgres + Storage bucket (private)
CV laptop at site: services/cv with IMARAH_BACKEND_URL = https://<vercel-domain>/api/v1/integrations/cv
```

- Migrations run on api deploy (pre-start command) against `DATABASE_URL_DIRECT`.
- Demo seed: `python -m scripts.seed_demo` creates demo org, users per role, projects, workers, 2 weeks of data.
- **Upload size via Vercel rewrite:** verify limit at deploy; if blocked, web uploads go directly to api origin with bearer token (CORS for that origin only).

## 8. CI (GitHub Actions)

`ci.yml` on PR + push to main, two jobs in parallel:
- **api:** uv sync → ruff check + format check → mypy → pytest (Postgres service) → coverage report.
- **web:** pnpm install → lint → typecheck → vitest → next build.

## 9. Observability & ops

- JSON logs with `request_id` (middleware), user/org ids; no secrets/PII in logs.
- `/healthz` (liveness), `/readyz` (DB reachable).
- `scripts/backup.sh` → `pg_dump` to local file (manual, before demos/migrations).

## 10. Key risks

| Risk | Mitigation |
|---|---|
| 7-day timeline | MoSCoW priorities; phases deliver vertical slices; S/C items cut first. |
| Free-tier sleep / pause | Warm-up before demo; external cron; local demo fallback via compose. |
| Tenant data leak | Central tenant repository + isolation test suite. |
| CV service late | Mock CV script; manual paths for attendance + violations work without CV. |
| Next.js ↔ FastAPI contract drift | Generated types from OpenAPI; regenerate in CI. |
