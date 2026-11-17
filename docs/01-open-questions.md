# 01 — Open Questions (Round 1)

Answer inline by number (e.g. `Q3: B`, or free text). **Rec** = my recommendation; "ok rec" accepts it.
Answered questions move into `decisions/` as ADRs.

---

## A. Scope, team, constraints

**Q1. Progress tracking & reporting** — proposal assigns to Ayaan. In your scope?
- A) Mine fully (backend + UI)  B) Ayaan does logic, I do UI/API  C) Ayaan's entirely
- Rec: clarify with team; design data model for it regardless (it depends on projects/tasks tables).
- ✅ **Answer (10 Nov):** A — Saad owns it fully.

**Q2. Module 1 / shared platform state** — does any code exist yet (PWA shell, auth, backend, repo)? Who builds shared parts: login, users/roles, app shell, deployment infra?
- Rec: I (Saad) own the shared platform since proposal gives me "PWA foundation"; Module 2 plugs into it.
- ✅ **Answer (10 Nov):** Nothing exists — greenfield. (Owner of shared platform parts: assumed Saad, confirm in Q4 follow-up.)

**Q3. Deadline** — today 10 Nov 2026. Exact date Module 2 must be demo-ready? Mid-term eval date? FYP-I final defense date?
- ✅ **Answer (10 Nov):** Module 2 demo-ready within 2 weeks → **target ~24 Nov 2026**. Proposal dates were tentative.

**Q4. Supervisor / FYP committee requirements** — mandated artifacts (SRS template, UML diagrams, test report, design doc)? Any mandated tech?
- ✅ **Answer (10 Nov):** None mandated now. Formal docs (SRS, UML, etc.) built next semester. Now: only lightweight internal design docs needed to build.

**Q5. Your experience** — which do you know well: React? Next.js? Node/Express/NestJS? Python FastAPI/Django? SQL/Postgres? Docker? (Stack choice should match team skill + deadline.)
- ✅ **Answer (10 Nov):** Knows most of them, willing to learn. Pick what suits project best.

---

## B. Domain & users

**Q6. Tenancy** — who is the "customer"?
- A) Single organization (one construction company using the system)
- B) Multi-tenant (many companies sign up, data isolated per company)
- Rec: **B-lite** — schema has `organization_id` on everything, but UI starts with one org. Cheap now, painful to retrofit later.
- ✅ **Answer (10 Nov):** **B — multi-tenant**, generalized system for many construction companies.

**Q7. Roles** — proposed set, confirm/edit:
- **Org Admin / Owner** (developer/builder) — everything, all projects
- **Project / Site Manager** — manages assigned site(s): workers, attendance, materials, progress
- **Contractor** — views own crew, own payments/attendance (read-mostly)
- **Accountant / HR** (optional) — payroll + insurance
- **Worker** — no login? or view own attendance/pay?
- **Authority/Viewer** (SBCA, read-only) — needed for Module 2?
- Rec: Admin, Site Manager, Contractor, Viewer. Workers = records, not users (most site labour won't use an app).
- 🟡 **Partial (10 Nov):** Admin, Site Manager, Contractor = **must**. Viewer + Worker login = **undecided, team to discuss**.
- ✅ **Answer (17 Nov):** Roles v1: Org Admin, Site Manager, Contractor, **Viewer** (read-only, assigned projects). Worker login deferred (later: CNIC + PIN self-service). Onboarding: self-service org sign-up → creator = Org Admin. Admin creates users with temp password, forced change on first login (no email v1). Contractor login created from contractor record. Non-admins see only assigned projects. One user ↔ one org. Seeded platform super-admin, no UI v1.

**Q8. Project/Site structure** — one project = one site? Or project → multiple sites? Do sites have phases/milestones?
- Rec: Organization → Project (= one site, has location, budget, dates) → Milestones/Tasks.
- ✅ **Answer (10 Nov):** A. Project fields: name, code, client name, address + lat/lng, start date, expected end date, budget (PKR), status (planning/active/on_hold/completed), assigned site manager(s). Must stay changeable later (migrations).

**Q9. Workers ↔ Contractors**
- Is a worker always under a contractor (subcontracted labour), or can org hire directly?
- Can a worker move between projects? Between contractors?
- Worker fields needed: CNIC, phone, trade/skill (mason, electrician…), photo, emergency contact, bank/JazzCash? (record only)
- Rec: worker belongs to 0..1 contractor; assigned to projects via assignment table with date ranges.
- ✅ **Answer (10 Nov):** Rec accepted. Worker has 0..1 current contractor (direct hire allowed); project assignments with start/end dates; max 1 active project at a time. Fields: full name, father name, CNIC (unique per org), phone, photo, trade (mason/carpenter/electrician/plumber/steel_fixer/labourer/helper/other), skill level (skilled/semi_skilled/unskilled), wage type + rate, emergency contact name + phone, address, join date, status (active/inactive/left), payment account (bank/JazzCash/Easypaisa, reference only).

**Q10. Contractors** — individual (thekedar) or firm? Track contracts (scope, amount, payment milestones)? Track payments made to contractor (record only)?
- ✅ **Answer (10 Nov):**
  - Type flag `individual`/`firm`. Fields: name, company name, CNIC/NTN, phone, email, address, trade specialty, status.
  - Contractor = user login linked to contractor record; can work on many projects in org.
  - Contracts tracked: project, scope, agreed amount, start/end, status.
  - Payments to contractor logged per contract (date, amount, method, reference) → balance computed.
  - **Ownership model — "employer manages worker":**
    - Contractor-supplied workers: contractor adds/edits, records payroll + worker insurance, assigns to projects where they hold a contract. Site Manager/Admin can also edit; org has read on all.
    - Direct-hire workers: Site Manager/Admin manage everything.
    - **Attendance always marked by Site Manager (later CV), never by contractor** — neutral source of truth; payroll derived from it.
    - Project-level insurance: Admin/Site Manager only.
  - Approval step for contractor-added workers: **skipped for v1**; audit who created each record.

**Q11. Attendance (manual now, CV later)**
- Granularity: present/absent per day? Check-in/check-out times? Half-day? Overtime hours?
- Who marks it: site manager (bulk daily sheet)?
- Rec: daily record per worker per project with `status`, `check_in`, `check_out`, `source` (`manual` | `cv`), so CV can plug in later without schema change.
- ✅ **Answer (10 Nov):** Rec accepted.
  - Record: status (`present`/`absent`/`half_day`/`leave`), optional check_in/check_out, overtime_hours, source (`manual`/`cv`). Unique per (worker, project, date).
  - Overtime stored as hours; pay rule in org settings, default 1.5× hourly (hourly = daily rate ÷ 8).
  - Entry UX: daily bulk sheet per project, everyone pre-filled "present", manager edits exceptions, saves once.
  - Editable until payroll for that period finalized → then locked.

**Q12. Payroll (record-only)**
- Wage types: daily wage? monthly salary? piece-rate? hourly?
- Auto-compute from attendance (days × rate + overtime − deductions)? Or manual entry?
- Advances/loans, deductions, bonuses?
- Pay period: weekly? monthly?
- Payslip PDF?
- Rec: daily & monthly wage types, auto-compute draft from attendance, manager adjusts, then "finalize" (locked); mark paid with date/method/reference. Payslip PDF.
- ✅ **Answer (17 Nov):** Rec accepted.
  - Wage types v1: `daily` (present × rate + half_day × rate/2) and `monthly` (salary × paid days ÷ working days). OT = OT hrs × hourly × 1.5; hourly = daily ÷ 8 or salary ÷ (working days × 8). Hourly + piece-rate deferred.
  - Pay period: per-org setting, `weekly` (default) or `monthly`.
  - Adjustment line items: `advance`, `deduction`, `bonus`, `allowance` (amount + note). Outstanding advances auto-deducted in next run.
  - Run lifecycle: `draft → review → finalized → paid`. Run = one project + period, scoped to workers the creator manages (contractor → own workers only). Finalize locks run + attendance for period. Mark paid per worker: date, method (cash/bank/JazzCash/Easypaisa), reference.
  - Payslip PDF per worker + CSV export per run.
  - Wage-rate history with effective dates (mid-period rate change handled).

**Q13. Insurance**
- Per worker? Per project (site insurance)? Both?
- Fields: provider, policy #, type, coverage, start/end, document upload.
- Expiry alerts?
- Rec: both worker + project policies, document upload, expiry warnings on dashboard.
- ✅ **Answer (17 Nov):** Rec accepted. One `insurance_policies` table, `scope = worker | project`; project group policy can cover many workers. Fields: type (accident/life/health/group_life/car/third_party/social_security/other), provider, policy no, coverage PKR, premium PKR, start/end, computed status (active/expiring_soon/expired), document upload, notes. Expiry window 30 days (org setting) → dashboard card + badges + in-app notification. "Uninsured workers" compliance view. Claims deferred.

**Q14. Materials**
- Inventory per project (stock in/out ledger)? Or only consumption log?
- Suppliers & purchase records?
- Planned quantities (BOQ / estimate) vs actual usage → overrun alert?
- Units (bags, tons, cft, nos)? Unit price for cost tracking?
- Rec: material catalog + per-project stock ledger (received / consumed / returned) + suppliers + optional planned qty for variance report. No full procurement workflow.
- ✅ **Answer (17 Nov):** Rec accepted. Org material catalog (name, category, unit, default price). Per-project stock ledger with transaction types received/consumed/returned/transferred/adjusted (reason). Computed balance, no negatives. Suppliers list linked to deliveries (challan no, photo). Optional planned qty → variance report + low-stock alerts (reorder level). Material cost per project vs budget. Purchase orders deferred. Recorded by Site Manager/Admin only; contractors read-only on own projects.

**Q15. Progress tracking**
- Milestones/tasks with % complete? Daily site reports (work done, photos, weather, issues)? Gantt view?
- Rec: Milestones → tasks with % and status; Daily Progress Report with photos; project % = weighted rollup.
- ✅ **Answer (17 Nov):** Rec accepted. Milestones (weight %, sum 100) → tasks (optional contractor/contract, planned/actual dates, % complete, status, weight). Computed rollup. Updates by Site Manager/Admin only; contractor read-only on own tasks. Progress history records (old/new %, note, photos, who, when, **effective_date**). DPR per project per day: summary, task updates, auto manpower from attendance, auto materials from ledger, weather dropdown, issues (category + text), photos, draft→submitted (locked). Overdue tasks + on-track badge (% done vs % time elapsed). Gantt = nice-to-have. Weekly/monthly progress PDF.
  - **Backfill:** missed days can be filled later. DPR/progress date = any past date ≥ project start, never future. Auto-fill uses that date's data. Late entries flagged (`is_late` = entered after report date) for audit. Current task % = update with latest effective_date; warn if backdated % contradicts later updates. Dashboard lists missing-DPR days (attendance exists, no DPR). Submitted DPR locked; Admin can reopen with reason (audited).

**Q16. Safety (non-CV part)** — manual incident/violation log? PPE issuance records? Or wait for CV module?
- Rec: add `safety_incidents` table now (manual entry, `source` field) so CV output lands in same place.
- ✅ **Answer (17 Nov):** Rec accepted. Incidents: type (near_miss/injury/property_damage/fatality), severity (low/medium/high/critical), datetime, location, involved workers (many), description, immediate action, photos, status open→investigating→closed, optional link to violation. Violations (manual + CV, one table): open→acknowledged→resolved/dismissed with note + actor; manager can tag worker on anonymous violation; contractor sees own workers' violations. Safety dashboard: daily compliance %, by type/contractor, repeat offenders, open incidents, days since last incident. PPE issuance = nice-to-have. Toolbox talks deferred.

**Q17. Reports** — which ones needed? (attendance sheet, payroll summary, material consumption, project progress, contractor ledger, insurance expiry). Format: on-screen, PDF, Excel/CSV?
- Rec: on-screen + PDF + CSV for the main 5.
- ✅ **Answer (17 Nov):** Rec accepted. Reports: R1 attendance sheet, R2 payroll summary, R3 payslip, R4 contractor ledger, R5 material stock/consumption, R6 progress report, R7 safety, R8 insurance status, R9 project summary. All on-screen with filters, role-scoped (contractor = own data). PDF: R2, R3, R6, R9. CSV: R1, R2, R4, R5, R7, R8. Must: R1–R6, R9. Should: R7, R8. PDFs server-side via HTML templates (WeasyPrint) with org branding. No scheduled/emailed reports v1.

**Q18. Other UX**
- Language: English only, or Urdu too?
- Currency PKR only?
- Offline use on site (mark attendance with no internet, sync later)?
- Notifications: in-app? email? none?
- Rec: English, PKR, online-only for v1 (offline sync is big complexity), in-app notifications only.
- ✅ **Answer (17 Nov):** Rec accepted. (a) English only, i18n-ready strings. (b) PKR, currency code in org settings, format `Rs 25,000`. (c) Store UTC, display org timezone (default Asia/Karachi), date format `17 Nov 2026`. (d) Online-only; PWA caches app shell + offline banner. (e) In-app notifications only (bell + unread): insurance expiring, low stock, new violation, overdue task, missing DPR, CV camera offline. (f) Site Manager screens mobile-first; admin screens desktop-first, all responsive. (g) Light + dark theme. (h) Org logo in header + PDFs.

---

## C. CV integration contract (even though models excluded)

**Q19.** How will Hadi's models deliver results?
- A) CV service calls our backend REST API (`POST /attendance/cv-events`, `POST /safety/cv-events`) with API key
- B) Our backend calls CV service (sends images/video frames)
- C) Message queue
- Rec: **A** — CV runs as separate Python service, pushes events to us. Keeps modules decoupled. Need: how does CV identify a worker (face embeddings? worker ID)? → needs Hadi's input; we store worker photos for enrollment.
- 🟡 **Pending:** to be settled in team meeting 11 Nov 2026 with Hadi.

**Q20.** Module 1's crack-detection model — same integration pattern? (Affects whether we build a generic "AI service" gateway.)
- ✅ **Answer (17 Nov):** Module 1 already built in a separate folder/repo. Focus = Module 2 now; Module 1 integrated into the PWA later.

---

## D. Technical stack & architecture

**Q21. Architecture style**
- Rec: **Modular monolith** backend (one deployable, modules = `auth`, `projects`, `workforce`, `payroll`, `materials`, `progress`, `reports`), plus separate AI/CV service(s) owned by Hadi. Microservices = overkill for 3-person FYP.

**Q22. Frontend**
- A) React + Vite + TypeScript + PWA plugin (SPA)  B) Next.js  C) Other
- UI kit: shadcn/ui + Tailwind? MUI? Ant Design (good for data-heavy admin tables)?
- Rec: **React + Vite + TS**, TanStack Query, React Router, **shadcn/ui + Tailwind**, TanStack Table, react-hook-form + zod, vite-plugin-pwa.

**Q23. Backend**
- A) Python **FastAPI** + SQLAlchemy + Alembic + Pydantic  B) Django + DRF  C) Node NestJS/Express + Prisma
- Rec: **FastAPI** — same language as Hadi's/Ayaan's AI code (easy integration, shared skills), auto OpenAPI docs, typed. (Django if you want built-in admin/auth; NestJS if team stronger in TS.)

**Q24. Database** — Rec: **PostgreSQL** (relational data, strong constraints, PostGIS later for Module 4 urbanization/maps).

**Q25. File storage** (worker photos, insurance docs, progress photos)
- Rec: S3-compatible object storage — Cloudinary / Supabase Storage / Cloudflare R2 (free tiers); MinIO locally.

**Q26. Auth**
- A) Own JWT (access + refresh) with RBAC  B) Managed (Supabase Auth / Clerk / Firebase)
- Rec: **A** — own JWT + RBAC; more to show in FYP, no vendor lock, role/org logic lives with us.

**Q27. Deployment & budget**
- Budget: zero (free tiers) or can pay a little (~$5–10/mo VPS)?
- University server available?
- Rec: Docker everything. Options: (i) free tier — Vercel/Netlify (FE) + Render/Railway (API) + Neon/Supabase (Postgres); (ii) one cheap VPS with Docker Compose + Caddy (HTTPS). (ii) more reliable for demo (free tiers sleep), and CV service with GPU/CPU needs a host anyway.
- ✅ **Answer (10 Nov):** **Free tiers only**, plus free trials/free tiers of paid clouds (e.g. AWS Free Tier).

**Q28. Repo & workflow**
- One monorepo for whole Imarah.Tech (frontend, backend, ai-services, docs) or separate repos?
- GitHub? Branching: `main` + feature branches + PR review?
- CI: GitHub Actions (lint, test, build)?
- Rec: monorepo on GitHub, trunk-based w/ short feature branches + PRs, CI on every PR. This folder isn't a git repo yet — want me to `git init` here, or is there an existing team repo?

**Q29. Testing standard**
- Rec: backend unit + API integration tests (pytest, test DB), ~70% coverage on services; frontend component tests for forms (Vitest) + a few Playwright e2e for critical flows (login, mark attendance, generate payroll).

**Q30. Process methodology** — 1-week sprints with a board (GitHub Projects)? Or just phase checklist in `06-plan.md`?
- Rec: phase plan + GitHub Projects board, 1-week iterations.

---

## ✅ Tech-stack batch answers (17 Nov) — see `decisions/ADR-001-tech-stack.md`

- **Q21** Modular monolith — accepted.
- **Q22** Frontend: **Next.js + TypeScript** (changed from Vite). Tailwind + shadcn/ui, TanStack Query, Serwist PWA.
- **Q23** FastAPI + SQLAlchemy + Alembic — accepted.
- **Q24** PostgreSQL — accepted.
- **Q25** Local MinIO; hosted **Supabase Storage**.
- **Q26** Own JWT + RBAC — accepted.
- **Q27** Local first; hosted DB on **Supabase** (instead of Neon); frontend Vercel, backend Render free.
- **Q28** Monorepo `imarah-tech/` created + git init.
- **Q29** Testing approach — accepted.
- **Q30** After planning: `docs/phases/` folder with one md per phase.
