# Decision Log

Short running log. Big architectural choices also get a full ADR file (`ADR-NNN-title.md`).

| # | Date | Decision | Source |
|---|---|---|---|
| D-001 | 2026-11-10 | Progress tracking & reporting is in Saad's scope (not Ayaan's). | Q1 |
| D-002 | 2026-11-10 | Greenfield — no existing code, repo, auth, or PWA shell. | Q2 |
| D-003 | 2026-11-10 | Module 2 demo-ready deadline: ~2026-11-24 (2 weeks). Scope must fit this. | Q3 |
| D-004 | 2026-11-10 | Stack chosen on merit; team comfortable with React/Next/FastAPI/Django/Node/Postgres/Docker. | Q5 |
| D-005 | 2026-11-10 | Multi-tenant SaaS: many construction companies, data isolated per organization. | Q6 |
| D-006 | 2026-11-10 | Required roles: Org Admin, Site Manager, Contractor. Viewer & Worker login TBD. | Q7 (partial) |
| D-007 | 2026-11-10 | Deployment on free tiers / free trials only (no paid hosting). | Q27 |
| D-008 | 2026-11-10 | No mandated formal docs/tech now; formal SRS/UML deferred to FYP-II. Keep internal docs lightweight but reusable for later SRS. | Q4 |
| D-009 | 2026-11-10 | Hierarchy: Organization → Project (1 project = 1 site) → Milestones → Tasks. Default project fields accepted. Schema evolves via versioned DB migrations; sub-sites can be added later without breaking changes. | Q8 |
| D-010 | 2026-11-10 | Worker → 0..1 contractor (direct hire allowed). Worker↔Project via dated assignment records; 1 active project per worker. CNIC unique per org. Default worker field list accepted (see Q9). | Q9 |
| D-011 | 2026-11-10 | Contractors: individual/firm flag; login account linked to contractor record; many projects per contractor; contracts + payment log per contract with computed balance. | Q10 |
| D-012 | 2026-11-10 | Ownership: "employer manages worker". Contractor manages own workers' records, payroll, worker insurance. Org manages direct hires + project insurance. Org reads all. | Q10 |
| D-013 | 2026-11-10 | Attendance marked only by Site Manager (later CV), never contractor — anti-padding; payroll computed from attendance. | Q10 |
| D-014 | 2026-11-10 | No approval workflow for contractor-added workers in v1; audit fields (created_by/updated_by) on all records. | Q10 |
| D-015 | 2026-11-10 | Attendance: status + optional times + overtime hours + source (manual/cv); unique per worker/project/day; daily bulk-sheet entry; locked once payroll period finalized; OT default 1.5× (org setting). | Q11 |
| D-016 | 2026-11-13 | **LOCKED.** CV attendance = Mode A only (camera at designated attendance point). Safety = real-time IP/mobile site camera(s) → PPE detection + tracking → crop → face-ID → identified or anonymous violation. Check-in-only PPE check rejected. | CV discussion |
| D-017 | 2026-11-13 | CV attendance + safety models owned by **Ayaan** (not Hadi as in proposal). Saad provides spec + API. | CV discussion |
| D-018 | 2026-11-13 | Environment strategy: build and test everything **locally first**, then host. CV service runs at edge (site laptop) reading cameras over LAN; sends only events + snapshots to backend. | CV discussion |
| D-019 | 2026-11-13 | Two CV ingest endpoints: `POST /integrations/cv/attendance-events`, `POST /integrations/cv/safety-events` (replaces unified observations idea). | CV discussion |
| D-020 | 2026-11-13 | Face embeddings computed + stored only in CV service; backend stores worker photos only, exposes worker list (delta via updated_since) + photo endpoint; CV re-syncs every 5 min. Enrollment requires biometric_consent. | CV discussion |
| D-021 | 2026-11-13 | Attendance feedback shown on site laptop screen (no kiosk hardware). Default station camera = laptop built-in webcam; site camera = phone IP-camera app over Wi-Fi. | CV discussion |
| D-022 | 2026-11-17 | Payroll: daily + monthly wage types (hourly/piece-rate deferred); per-org pay period (weekly default / monthly); adjustment line items (advance/deduction/bonus/allowance, advances auto-recovered); run lifecycle draft→review→finalized→paid, scoped per project + manager; finalize locks attendance; payslip PDF + CSV; wage-rate history with effective dates. | Q12 |
| D-023 | 2026-11-17 | Insurance: single policies table with scope worker/project; group policies cover many workers; document upload; computed status; 30-day expiry alerts (in-app); uninsured-workers view; claims deferred. | Q13 |
| D-024 | 2026-11-17 | Materials: org catalog; per-project transaction ledger (received/consumed/returned/transferred/adjusted) with computed non-negative balance; suppliers + deliveries; planned qty variance + low-stock alerts; cost vs budget; no purchase orders v1; entry by Site Manager/Admin only, contractor read-only. | Q14 |
| D-025 | 2026-11-17 | Progress: milestones (weights sum 100) → tasks; computed rollup; updates by Site Manager/Admin only; progress history with effective_date; DPR per project/day with auto manpower + materials; overdue + on-track badge; Gantt nice-to-have. Backfill allowed for any past date ≥ project start (no future), late entries flagged, missing-DPR list, submitted DPR locked (Admin reopen w/ reason). | Q15 |
| D-026 | 2026-11-17 | Safety (manual): incident log (type, severity, involved workers, photos, open→investigating→closed, optional violation link); violation workflow open→acknowledged→resolved/dismissed, manual worker tagging on anonymous; safety dashboard; PPE issuance nice-to-have; toolbox talks deferred. | Q16 |
| D-027 | 2026-11-17 | Reports R1–R9 (must: R1–R6, R9; should: R7, R8); on-screen + role-scoped; PDF for R2/R3/R6/R9 via server-side HTML→PDF (WeasyPrint) with org branding; CSV for R1/R2/R4/R5/R7/R8; no scheduled/email reports v1. | Q17 |
| D-028 | 2026-11-17 | UX: English (i18n-ready); PKR; UTC storage + org timezone display; online-only (PWA shell cache + offline banner); in-app notifications only; mobile-first for Site Manager flows, desktop-first admin; light/dark theme; org logo branding. | Q18 |
| D-029 | 2026-11-17 | Roles v1: Org Admin, Site Manager, Contractor, Viewer (read-only). Worker login deferred. Self-service org sign-up; admin-created users with temp password + forced change; contractor login linked to contractor record; project-scoped access for non-admins; one user per org; seeded platform super-admin (no UI). | Q7 |
| D-030 | 2026-11-17 | Module 1 exists in separate repo; not touched now. Module 2 built as the platform base (auth, orgs, app shell) designed so Module 1 can be integrated later as another module. | Q20 |
| D-031 | 2026-11-17 | Tech stack per **ADR-001**: modular-monolith FastAPI + PostgreSQL backend; **Next.js + TypeScript** PWA frontend (frontend-only, same-origin `/api` proxy); hosted DB + storage on **Supabase** (plain Postgres + S3 storage, not Supabase Auth); local Docker Compose with Postgres + S3-compatible storage (MinIO→RustFS, D-039); Vercel + Render for hosting. | Q21–Q27 |
| D-032 | 2026-11-17 | Module 2 stack is the standard; Module 1 will be migrated to match when integrated. | Q20/Q22 |
| D-033 | 2026-11-17 | Monorepo `imarah-tech/` created with git (`main`); docs moved into it. Proposal PDF kept outside repo (contains personal data). | Q28 |
| D-034 | 2026-11-17 | After questions complete: create `docs/phases/` with one `.md` per implementation phase to guide coding. | Q30 |
| D-035 | 2026-11-17 | Open points P1–P7 accepted as recommended (user started Phase 0 on the drafted plan): OA+SM create contracts, OA-only contractor payments; Viewer hides personal/financial data; contractor-only payroll for own workers; leave unpaid (daily) / paid (monthly); work week Mon–Sat; weekly period starts Monday; OA-only project creation. | 02-requirements §9 |
| D-036 | 2026-11-17 | Tooling deviation from ADR-001: **npm** (not pnpm) and **venv + pip** (not uv) — both already installed, avoids global installs. Local Python 3.14, Docker image Python 3.12; `requires-python >= 3.12`. | Phase 0 |
| D-037 | 2026-11-17 | Frontend deviations from ADR-001 found while building Phase 0 (Next.js 16.4): **hand-written service worker** (`public/sw.js`, app-shell cache only) instead of Serwist; **client-side auth guard** instead of Next middleware/proxy (refresh cookie is scoped to `/api/v1/auth`, so pages cannot see it; no sensitive data is server-rendered); **minimal typed `t()` helper** over `messages/en.json` instead of next-intl; **simple server-paginated DataTable** instead of TanStack Table; shadcn now ships on **Base UI** (`render` prop, not `asChild`). | Phase 0 |
| D-038 | 2026-11-17 | Library versions resolved at setup: FastAPI 0.163, SQLAlchemy **2.1** (typed `Select[M]`), Pydantic 2.14; Next.js 16.4 (Cache Components on), React 19.3, Tailwind 4.3, Zod 4, Vitest 5. | Phase 0 |
| D-039 | 2026-11-17 | Local object storage = **RustFS 1.0.6** (Apache-2.0, S3-compatible) instead of MinIO: MinIO no longer publishes Docker images. API creates the bucket on startup in `local` env (no `mc` init container). Hosted remains Supabase Storage; code is S3-generic. | Phase 0 |
| D-040 | 2026-11-17 | Super-admin seed email must pass the same validator as login (`.local` / reserved TLDs rejected); default `superadmin@imarah.tech`. Standalone scripts import `app.db_models` to register all mappers. | Phase 0 |
| D-041 | 2026-11-17 | Phase 1 rules settled in code: SM sees **all org workers** (pool for assigning) but writes only on member projects; CT project visibility = any non-cancelled contract, but **assigning workers needs an active contract** (BR-CT-1); one login per contractor (unique `users.contractor_id`); archiving a worker frees their CNIC (partial unique index) and ends open assignments; contract with payments cannot be archived (cancel instead); contractor with active contracts cannot be archived; assignment cannot start before project start. | Phase 1 |
| D-042 | 2026-11-17 | Frontend: dynamic route params resolved inside `<Suspense>` via `WithParams` (Next 16 Cache Components); types generated with `openapi-typescript --default-non-nullable false` so defaulted request fields stay optional; local form edits use a *draft state* pattern instead of syncing server data into state in effects (React compiler lint). | Phase 1 |

## Pending


- (none — Q7 resolved by D-029)
