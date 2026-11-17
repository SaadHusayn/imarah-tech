# ADR-001 — Technology Stack & Architecture

| | |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-11-17 |
| **Deciders** | Saad Hussain (team agreed) |
| **Covers** | Q21–Q30 in `01-open-questions.md` |

## Context

- Greenfield multi-tenant SaaS for construction companies (D-005).
- Very short timeline for Module 2 demo; one main developer on platform.
- AI/CV services are Python (Ayaan, Hadi). Module 1 exists in another repo and will be **migrated to this stack** (Module 2 sets the standard).
- Free hosting tiers only (D-007); local-first development (D-018).
- Proposal requires a PWA usable on web + mobile.

## Decision

### Architecture
- **Modular monolith** backend. Modules: `auth`, `orgs`, `projects`, `workforce`, `contractors`, `attendance`, `payroll`, `insurance`, `materials`, `progress`, `safety`, `reports`, `notifications`, `integrations/cv`. Layers per module: router → service → repository; Pydantic schemas at the boundary.
- **Multi-tenancy:** shared DB, shared schema, `organization_id` on every tenant table; enforced centrally in the repository/base-query layer. Postgres RLS optional later.
- **API:** REST under `/api/v1`, auto OpenAPI. Frontend uses a **typed client generated from OpenAPI**.
- **AI/CV:** separate services; CV pushes events (see `cv-spec-for-ayaan.md`); Module 1 AI called asynchronously by backend jobs (later).

### Backend
- Python 3.12, **FastAPI**, SQLAlchemy 2.0, Alembic, Pydantic v2.
- **PostgreSQL 16.**
- Auth: own JWT — access token (15 min) + refresh token (7 days, httpOnly cookie, rotation); Argon2 password hashing; RBAC + project-scope checks as FastAPI dependencies.
- Background jobs: APScheduler in-process (end-of-day attendance, expiry checks, notifications).
- PDF: WeasyPrint (HTML templates).
- Tooling: uv, ruff, mypy (light), pytest.

### Frontend
- **Next.js (App Router) + TypeScript.** Used as **frontend only** — business logic stays in FastAPI; no domain logic in Next route handlers.
- **Same-origin API proxy:** Next.js rewrites `/api/*` → FastAPI so the refresh-token cookie is first-party (avoids third-party-cookie blocking when frontend and backend are on different hosts).
- PWA: Serwist (`@serwist/next`) — manifest, app-shell caching, offline banner.
- UI: Tailwind CSS + shadcn/ui (light/dark), lucide icons.
- Data: TanStack Query (server state), Zustand (small client state); typed client via `openapi-typescript` + `openapi-fetch`.
- Forms/tables/charts/i18n: react-hook-form + zod, TanStack Table, Recharts, next-intl (or react-i18next).
- Tooling: pnpm, ESLint + Prettier, Vitest + React Testing Library.

### Data & files
| | Local | Hosted |
|---|---|---|
| Database | PostgreSQL 16 (Docker) | **Supabase** (used as plain Postgres; **not** Supabase Auth) |
| Object storage | RustFS (Docker, S3 API) — MinIO images no longer published (D-039) | **Supabase Storage** (S3-compatible) — same vendor as DB; code uses S3 API so R2/MinIO swappable |

### Deployment
- Local: Docker Compose (postgres, storage [RustFS], api, web).
- Hosted: frontend **Vercel**; backend **Render** free (Docker) — alternatives Oracle Always-Free VM / AWS free credits; DB + storage **Supabase**.
- Free-tier limits (sleep, pause on inactivity, quotas) re-verified at deploy time.

### Process
- **Monorepo** `imarah-tech/` (git, `main` branch): `apps/web`, `apps/api`, `services/cv`, `docs/`.
- Feature branches + PRs, Conventional Commits; GitHub Actions CI (lint, type-check, test, build).
- Testing focus: business rules (payroll maths, attendance rules, tenant isolation, permissions) with pytest on real Postgres; Vitest for key UI logic; Playwright E2E if time allows.
- Implementation guided by `docs/phases/*.md` (created after planning).

## Consequences

- ➕ One language with AI services; typed contracts end-to-end; free-tier deployable; Module 1 has a clear target stack.
- ➕ Next.js gives good routing/layouts and first-class Vercel hosting.
- ➖ Two runtimes (Node + Python) to deploy; mitigated by Docker Compose locally.
- ➖ Free tiers sleep/pause → warm up before demos.
- ➖ Next.js adds SSR concepts not needed for a dashboard app; we mostly use client components for data screens.

## Alternatives considered

- Django + DRF — more batteries (admin), but slower to shape a clean typed API; FastAPI chosen.
- NestJS — would unify language with frontend, but splits from Python AI stack.
- React + Vite SPA — simpler; team chose Next.js.
- Neon for hosted DB — replaced by Supabase (DB + storage in one place).
- Supabase Auth — rejected; own JWT keeps role/org logic in our code.
