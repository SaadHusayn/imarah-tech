# 02 — Requirements (Module 2: Construction Site Management)

| | |
|---|---|
| **Status** | v0.2 — open points P1–P7 resolved as recommended (D-035) |
| **Sources** | Proposal (`00-project-context.md`), answered questions (`01-open-questions.md`), decisions D-001…D-034 |
| **Priority key** | **M** = Must (demo), **S** = Should (if time), **C** = Could (later) |

---

## 1. Scope

Module 2 is a **multi-tenant web PWA** where construction companies manage projects, workforce, contractors, attendance, payroll records, insurance, materials, progress, and safety, with integration points for a CV service (attendance + PPE). It is also the **platform base** (auth, organizations, app shell) for other Imarah.Tech modules.

**Out of scope (v1):** real payments, worker self-service login, offline data entry, email/SMS/push, purchase orders, piece-rate/hourly wages, insurance claims, toolbox talks, multi-org users, CV model development (Ayaan), Module 1/3/4 features.

---

## 2. Actors & roles

| Code | Actor | Description |
|---|---|---|
| **SA** | Platform super admin | System owner (Saad). Seeded account, no UI in v1. |
| **OA** | Org Admin | Company owner/admin. Full control of their organization. Created via self sign-up. |
| **SM** | Site Manager | Runs assigned projects day-to-day: attendance, materials, progress, safety, direct-hire workers. |
| **CT** | Contractor | Thekedar / subcontractor firm. Manages own workers, their payroll and insurance. Sees only own data on projects where they hold a contract. |
| **VW** | Viewer | Read-only on assigned projects (client, investor, auditor). |
| **CV** | CV device | Machine actor (CV service on site laptop). Authenticates with API key. |

### 2.1 Project scope rules

- **OA** sees all projects in the org.
- **SM**, **VW** see projects they are **assigned to** (project membership).
- **CT** sees projects where they have a **contract** (any status except `cancelled`) — derived, no manual assignment.
- A user belongs to exactly **one** organization.

---

## 3. Permission matrix

`RW` = create/read/update/archive, `R` = read, `R*` = read own scope only, `—` = none. "Own" for CT = own contractor record, own workers, own contracts.

| Resource | OA | SM | CT | VW |
|---|---|---|---|---|
| Organization settings, branding | RW | R | — | — |
| Users & roles | RW | — | — | — |
| CV devices / API keys | RW | R | — | — |
| Projects (create, edit, archive) | RW | R (assigned) | R* | R (assigned) |
| Project members (assign SM/VW) | RW | R | — | — |
| Milestones & tasks (structure) | RW | RW (assigned) | R* (own tasks) | R |
| Contractors (records, login creation) | RW | RW | R* (own profile) | — |
| Contracts | RW | **?** (§9 P1) | R* | — |
| Contractor payments | RW | **?** (§9 P1) | R* | — |
| Workers — direct hire | RW | RW | — | R (§9 P2) |
| Workers — contractor-supplied | RW | RW | RW* | R (§9 P2) |
| Worker ↔ project assignment | RW | RW (assigned) | RW* (own workers → contracted projects) | R |
| Attendance (mark/edit) | RW | RW (assigned) | R* | R (summary) |
| Payroll — direct hires | RW | RW (assigned) | — | **?** (§9 P2) |
| Payroll — contractor workers | RW | RW (assigned) | RW* | **?** (§9 P2) |
| Insurance — worker policies | RW | RW | RW* (own workers) | — |
| Insurance — project policies | RW | RW (assigned) | R* | R |
| Materials catalog, suppliers | RW | RW | R | R |
| Material transactions | RW | RW (assigned) | R* | R |
| Progress updates, DPR | RW | RW (assigned) | R* | R |
| DPR reopen | RW | — | — | — |
| Safety violations (review, tag) | RW | RW (assigned) | R* (own workers) | R |
| Safety incidents | RW | RW (assigned) | R* (involving own workers) | R |
| Reports | per above scope | per above scope | per above scope | per above scope |
| Notifications | own | own | own | own |

---

## 4. Assumptions & constraints

| ID | Assumption / constraint |
|---|---|
| A-1 | Every project defines ≥1 attendance point (physical or virtual) where the station laptop sits. |
| A-2 | Site camera covers the main open work area; enclosed floors/basements not covered. |
| A-3 | One project = one site (D-009). |
| A-4 | A worker has at most one active project assignment at a time (D-010). |
| A-5 | Currency PKR; timezone per org (default Asia/Karachi); stored in UTC (D-028). |
| A-6 | Records are **archived (soft-deleted)**, never hard-deleted, once referenced by financial/attendance data. |
| A-7 | Free-tier hosting; cold starts acceptable outside demo (D-007). |
| A-8 | Workers consent to biometric (face) processing at registration; no consent → no CV enrollment (D-020). |
| C-1 | Module 2 demo-ready ~2026-11-24 (D-003). |
| C-2 | Stack fixed by ADR-001. |

---

## 5. Functional requirements

### 5.1 Platform: auth, organizations, users (AUTH / ORG)

| ID | Requirement | P |
|---|---|---|
| AUTH-01 | Self sign-up: name, email, password, company name → creates organization + OA user. | M |
| AUTH-02 | Login with email + password; JWT access token + rotating refresh token (httpOnly cookie). | M |
| AUTH-03 | Logout (revokes refresh token). | M |
| AUTH-04 | OA creates users (name, email, role, projects) with temporary password; user **must** change it at first login. | M |
| AUTH-05 | User changes own password. OA resets a user's password (new temp password). | M |
| AUTH-06 | OA deactivates/reactivates users; deactivated users cannot log in. | M |
| AUTH-07 | Login rate limiting / lockout after repeated failures. | S |
| AUTH-08 | Email-based invites and password reset. | C |
| ORG-01 | Org settings: name, logo, timezone, currency, pay period (weekly/monthly), week start day, work week days, default shift (start/end), break minutes, OT multiplier, attendance thresholds (full/half-day hours), insurance expiry window, CV defaults. | M |
| ORG-02 | Org logo shown in app header and on PDFs. | S |
| ORG-03 | Light / dark theme toggle (per user). | S |

### 5.2 Projects, milestones, tasks (PRJ)

| ID | Requirement | P |
|---|---|---|
| PRJ-01 | OA creates/edits/archives projects: name, code (unique in org), client name, address, lat/lng, geofence radius, start date, expected end date, budget (PKR), status (planning/active/on_hold/completed). | M |
| PRJ-02 | OA assigns SM and VW users to projects. | M |
| PRJ-03 | Project list + project overview page (key numbers from all modules). | M |
| PRJ-04 | Milestones: name, planned/actual start/end, weight %, status. Weights per project must sum to 100 (validated, warning until satisfied). | M |
| PRJ-05 | Tasks: name, milestone, optional contract, planned/actual start/end, % complete (via updates), status (not_started/in_progress/blocked/done), weight. | M |
| PRJ-06 | Project PPE requirements (helmet, vest, boots, gloves, mask, harness). | M |

### 5.3 Contractors & contracts (CON)

| ID | Requirement | P |
|---|---|---|
| CON-01 | Contractor records: type (individual/firm), name, company name, CNIC/NTN, phone, email, address, trade specialty, status. | M |
| CON-02 | Optionally create a login (CT user) linked to a contractor record. | M |
| CON-03 | Contracts: contractor, project, scope description, agreed amount, start/end, status (draft/active/completed/cancelled). | M |
| CON-04 | Contractor payments (record only): contract, date, amount, method (cash/bank/cheque/JazzCash/Easypaisa), reference, note. | M |
| CON-05 | Contract balance = agreed − Σ payments, shown on contract and contractor ledger. | M |

### 5.4 Workforce (WRK)

| ID | Requirement | P |
|---|---|---|
| WRK-01 | Worker records: full name, father name, CNIC (unique per org), phone, photo, trade, skill level, contractor (nullable = direct hire), emergency contact, address, join date, status (active/inactive/left), payment account (type + number, reference only), biometric consent flag. | M |
| WRK-02 | Wage rate history: wage type (daily/monthly), rate, effective-from date. Current rate = latest effective ≤ date. | M |
| WRK-03 | Worker ↔ project assignments with start/end dates; max one active assignment per worker (A-4). | M |
| WRK-04 | Worker list with search and filters (project, contractor, trade, status). | M |
| WRK-05 | Worker profile: details, assignments history, attendance summary, payroll history, insurance, violations. | M |
| WRK-06 | Photo guidance on upload (frontal face, good light) for CV enrollment. | S |
| WRK-07 | Bulk import workers from CSV. | C |

### 5.5 Attendance (ATT)

| ID | Requirement | P |
|---|---|---|
| ATT-01 | Daily attendance sheet per project/date: lists workers assigned on that date; default `present` + default shift times; manager edits exceptions; saves whole day in one request. | M |
| ATT-02 | Record per (worker, project, date): status (present/absent/half_day/leave), check-in, check-out, overtime hours, source (manual/cv), notes. | M |
| ATT-03 | Filter sheet by contractor; summary counts. | M |
| ATT-04 | Attendance for a period becomes **read-only** once a payroll run covering it is finalized. | M |
| ATT-05 | CV-derived rows appear with "CV" badge + confidence; flagged rows (low confidence, single sighting, liveness failed) shown first for review. | M |
| ATT-06 | Manager override of a CV row sets source = manual; original kept in audit log. | M |
| ATT-07 | End-of-day job computes CV attendance status (BR-ATT) and marks assigned workers with no record as absent **only for projects with CV enabled**. | M |
| ATT-08 | Backdated attendance entry allowed (any past date ≥ project start, not future, not locked). | M |

### 5.6 Payroll (PAY)

| ID | Requirement | P |
|---|---|---|
| PAY-01 | Generate payroll run for project + period (per org pay period) → draft lines per worker computed from attendance + wage history (BR-PAY). Scope: workers the creator manages (CT → own workers; SM/OA → direct hires and, optionally, contractor workers — §9 P3). | M |
| PAY-02 | Adjustment line items per worker: advance, deduction, bonus, allowance (amount + note). Outstanding advances auto-deducted in next run. | M |
| PAY-03 | Run lifecycle: draft → review → finalized → paid. Regenerate allowed in draft/review. Finalize locks run + attendance. | M |
| PAY-04 | Mark paid per worker line: date, method, reference. Run becomes `paid` when all lines paid. | M |
| PAY-05 | Payslip PDF per worker; CSV export per run. | M |
| PAY-06 | Overlapping runs for the same worker and period are rejected. | M |

### 5.7 Insurance (INS)

| ID | Requirement | P |
|---|---|---|
| INS-01 | Policies with scope worker or project: type, provider, policy no, coverage, premium, start/end, document upload, notes. | M |
| INS-02 | Project group policy can list covered workers. | S |
| INS-03 | Computed status: active / expiring_soon (≤ org window, default 30 d) / expired. | M |
| INS-04 | Expiry dashboard card + badges + in-app notification. | M |
| INS-05 | Uninsured-workers view per project. | S |

### 5.8 Materials (MAT)

| ID | Requirement | P |
|---|---|---|
| MAT-01 | Org material catalog: name, category, unit, default unit price, reorder level. | M |
| MAT-02 | Suppliers: name, contact person, phone, address, materials supplied. | M |
| MAT-03 | Per-project transactions: received (supplier, qty, unit price, challan no, photo), consumed (qty, optional task), returned, transferred (to project), adjusted (reason). | M |
| MAT-04 | Stock balance per project/material computed; transaction rejected if balance would go negative. | M |
| MAT-05 | Planned quantity per project/material → variance report. | S |
| MAT-06 | Low-stock alert when balance < reorder level. | S |
| MAT-07 | Material cost per project vs budget on dashboard. | M |

### 5.9 Progress & DPR (PRG)

| ID | Requirement | P |
|---|---|---|
| PRG-01 | Progress update on a task: new %, note, photos, effective date (≤ today, ≥ project start). History kept. | M |
| PRG-02 | Rollup: milestone % = weighted avg of tasks; project % = Σ milestone weight × %. | M |
| PRG-03 | Warn if backdated % contradicts later updates. Late entries flagged. | S |
| PRG-04 | DPR per project/day: summary, task updates of that day, auto manpower (from attendance), auto materials consumed (from ledger), weather, issues (category + text), photos; draft → submitted (locked). | M |
| PRG-05 | OA can reopen a submitted DPR with reason (audited). | S |
| PRG-06 | Overdue tasks; project on-track badge (% complete vs % time elapsed). | M |
| PRG-07 | Missing-DPR list (days with attendance but no DPR). | S |
| PRG-08 | Gantt/timeline view. | C |

### 5.10 Safety (SAF)

| ID | Requirement | P |
|---|---|---|
| SAF-01 | Violations (manual + CV in one table): project, worker (nullable), contractor (derived), types, detected_at, source, confidence, snapshot, status open → acknowledged → resolved/dismissed, notes, reviewer. | M |
| SAF-02 | Manual violation entry by SM. | M |
| SAF-03 | Tag worker on anonymous violation. | M |
| SAF-04 | Incidents: type, severity, datetime, location, involved workers, description, action taken, photos, status open → investigating → closed, optional violation link. | M |
| SAF-05 | Safety dashboard: daily compliance %, by type/contractor, repeat offenders, open incidents, days since last incident. | S |
| SAF-06 | PPE issuance records. | C |

### 5.11 CV integration (CVI) — contract in `cv-spec-for-ayaan.md`

| ID | Requirement | P |
|---|---|---|
| CVI-01 | OA registers CV device for project(s) → API key shown once (stored hashed); revoke/rotate. | M |
| CVI-02 | Endpoints: config, heartbeat, worker list (delta), worker photo, attendance events (batch, idempotent), safety events (multipart, idempotent). | M |
| CVI-03 | Attendance events → sightings → check-in/out live, status at end of day (BR-ATT). | M |
| CVI-04 | Safety events → violations with snapshot; dedupe by event_id. | M |
| CVI-05 | Camera online/offline status from heartbeat; notification when offline > 5 min. | S |
| CVI-06 | Enrollment failures from heartbeat shown on worker profile ("retake photo"). | S |
| CVI-07 | Mock CV script that posts fake events (for dev/demo). | M |

### 5.12 Dashboard, reports, notifications (DSH / RPT / NTF)

| ID | Requirement | P |
|---|---|---|
| DSH-01 | Org dashboard (OA): projects overview, headcount today, labour + material cost vs budget, alerts. | M |
| DSH-02 | Project dashboard: today's attendance, progress %, on-track badge, open violations, low stock, expiring insurance. | M |
| DSH-03 | Contractor dashboard: own workers, today's attendance, contract balances, violations. | S |
| RPT-01…09 | Reports R1–R9 per D-027 (R1–R6, R9 = M; R7, R8 = S). PDF for R2/R3/R6/R9; CSV for R1/R2/R4/R5/R7/R8. | M/S |
| NTF-01 | In-app notifications with unread count: insurance expiring, low stock, new violation, overdue task, missing DPR, camera offline. | S |

### 5.13 Cross-cutting (X)

| ID | Requirement | P |
|---|---|---|
| X-01 | Every record stores created_by/at, updated_by/at. | M |
| X-02 | Audit log for sensitive changes: attendance edits, payroll finalize/paid, DPR reopen, violation status, user role changes. | M |
| X-03 | Archive (soft delete) instead of delete for referenced records (A-6). | M |
| X-04 | File uploads (photos, PDFs): type + size validation (images ≤ 5 MB, PDFs ≤ 10 MB). | M |
| X-05 | Pagination, search, sorting on all list screens. | M |

---

## 6. Business rules

### BR-ATT — attendance

| ID | Rule |
|---|---|
| BR-ATT-1 | One record per (worker, project, date). |
| BR-ATT-2 | Manual default: status present, check-in/out = org shift. |
| BR-ATT-3 | CV: check_in = first accepted sighting of the day; check_out = last. Accepted = worker assigned to project that day, id_confidence ≥ project threshold, liveness ≠ failed. Below threshold / liveness failed → stored as flagged sighting, not applied. |
| BR-ATT-4 | hours = (check_out − check_in) − break minutes. |
| BR-ATT-5 | CV status at end-of-day job: hours ≥ full_day_hours (default 7) → present; ≥ half_day_hours (3.5) → half_day; single sighting → present + flag "missing exit"; no sightings → absent. Leave only manual. Manual records are never overwritten by the job. |
| BR-ATT-6 | overtime_hours = max(0, check_out − shift_end), rounded down to 0.5 h. Manual: entered by manager. |
| BR-ATT-7 | Locked when a finalized payroll run covers the date for that worker. |
| BR-ATT-8 | No attendance for dates in the future, before project start, or outside the worker's assignment. |

### BR-PAY — payroll

| ID | Rule |
|---|---|
| BR-PAY-1 | Period = org pay period (weekly from week start day, or calendar month). |
| BR-PAY-2 | Rate per day comes from wage history effective on that day (handles mid-period changes). |
| BR-PAY-3 | **Daily wage:** base = Σ over days (present → rate, half_day → rate/2, absent → 0, leave → 0). |
| BR-PAY-4 | **Monthly:** daily equivalent = salary ÷ working days in that month (org work week). base = Σ over working days (present → 1, half_day → 0.5, absent → 0, leave → see §9 P4) × daily equivalent. |
| BR-PAY-5 | hourly = daily rate ÷ 8 (daily) or daily equivalent ÷ 8 (monthly). OT pay = OT hours × hourly × org OT multiplier (default 1.5). |
| BR-PAY-6 | net = base + OT + bonuses + allowances − deductions − advance recovery. Net < 0 → error, manager must adjust. |
| BR-PAY-7 | Advance recovery: outstanding advances (given, not yet recovered) deducted in next run, up to net ≥ 0; remainder carried forward. |
| BR-PAY-8 | Finalized run immutable; corrections via adjustment in next run. |
| BR-PAY-9 | Money stored as `NUMERIC(14,2)` PKR (never float); rounding half-up at line level. |

### BR-OTHER

| ID | Rule |
|---|---|
| BR-MAT-1 | balance = received − consumed − returned − transferred_out + transferred_in ± adjusted; must stay ≥ 0. |
| BR-PRG-1 | Current task % = update with latest effective_date (ties → latest created_at). Task done ⇔ 100 %. |
| BR-PRG-2 | on_track = project % ≥ (elapsed days ÷ total planned days) × 100 − 5 (tolerance). |
| BR-INS-1 | expiring_soon if 0 ≤ end_date − today ≤ window; expired if end_date < today. |
| BR-SAF-1 | Violation contractor = worker's contractor at detection time. |
| BR-CT-1 | CT can assign own workers only to projects where CT has an active contract. |
| BR-TEN-1 | Every query is scoped by organization; cross-org access returns 404. |

---

## 7. Key use cases (summary)

| ID | Use case | Actor | Main flow |
|---|---|---|---|
| UC-01 | Register organization | Visitor | Sign up → org + OA created → onboarding: settings, first project. |
| UC-02 | Add staff user | OA | Create user + role + projects → temp password shown → user logs in → forced change. |
| UC-03 | Onboard contractor | OA/SM | Create contractor → create contract on project → optional login. |
| UC-04 | Register worker | SM/CT | Form + photo + consent → wage rate → assign to project. |
| UC-05 | Mark daily attendance | SM | Open sheet → adjust exceptions → save. |
| UC-06 | Review CV attendance | SM | Open sheet → review flagged rows → override → save. |
| UC-07 | Run payroll | SM/CT | Choose project + period → generate → adjust → finalize → mark paid → payslips. |
| UC-08 | Record contractor payment | OA | Open contract → add payment → balance updates. |
| UC-09 | Receive / consume material | SM | Add transaction → balance + cost update → low-stock alert. |
| UC-10 | Update progress & submit DPR | SM | Update task % → write DPR (auto manpower/materials) → submit. |
| UC-11 | Review safety violation | SM | Open violation → view snapshot → tag worker → acknowledge/resolve/dismiss. |
| UC-12 | Log incident | SM | Create incident → involved workers → photos → investigate → close. |
| UC-13 | Generate report | OA/SM/CT | Choose report + filters → view → PDF/CSV. |
| UC-14 | Register CV device | OA | Create device for project → copy API key → configure CV laptop. |
| UC-15 | CV sends events | CV | Sync gallery → post attendance/safety events → backend applies rules. |

---

## 8. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Security | OWASP Top 10 basics: Argon2 hashing, parameterized queries (ORM), input validation (Pydantic/zod), CORS restricted, security headers, secrets in env only. |
| NFR-02 | Security | **Tenant isolation**: automated tests prove a user of org A cannot read/write org B data on every module. |
| NFR-03 | Security | Role + project-scope authorization on every endpoint; tests per role for key endpoints. |
| NFR-04 | Security | CV API keys stored hashed; rate limited; scoped to org + projects. |
| NFR-05 | Privacy | CNIC + phone visible only to OA/SM/owning CT; biometric consent required for CV enrollment; snapshots retained 90 days (configurable). |
| NFR-06 | Performance | p95 API latency < 500 ms for list/detail endpoints at 10k workers/org; attendance sheet for 200 workers loads < 2 s and saves < 2 s. |
| NFR-07 | Performance | CV attendance event → visible on sheet < 10 s (online). |
| NFR-08 | Usability | Site-manager flows usable on 360 px wide phone; key actions ≤ 3 taps from project page. |
| NFR-09 | Usability | Light/dark themes; WCAG AA contrast; form errors inline. |
| NFR-10 | Reliability | Idempotent CV ingestion; DB constraints enforce key business rules (unique, non-negative stock, single active assignment). |
| NFR-11 | Maintainability | Modular monolith boundaries; lint + type-check + tests in CI; ≥ 70 % coverage on backend service layer. |
| NFR-12 | Portability | Whole stack runs locally with one `docker compose up`. |
| NFR-13 | Observability | Structured JSON logs with request id; health endpoint `/healthz`. |
| NFR-14 | Data | Versioned migrations (Alembic); seed script with demo org/data; manual backup script (`pg_dump`). |
| NFR-15 | i18n | All UI strings in message files (English only v1). |

---

## 9. Open points (need answer)

| ID | Question | Recommendation |
|---|---|---|
| **P1** | Who manages **contracts and contractor payments**: OA only, or SM too? | **OA + SM** create contracts; **OA only** records payments (money side stays with owner). |
| **P2** | What can a **Viewer** see? | Everything read-only on assigned projects **except** worker personal data (CNIC/phone), wages, payroll, contract amounts and payments. Sees progress, attendance counts, materials, safety, project cost totals. |
| **P3** | Can **SM/OA run payroll for contractor-supplied workers**, or only the contractor? | **Only the contractor** runs payroll for own workers (they pay them); SM/OA can **view** it. Avoids two parties creating conflicting runs. SM/OA run payroll for direct hires. |
| **P4** | Is **leave paid**? | Daily wage: leave unpaid. Monthly staff: leave paid (counts as present) — simple v1, no leave balances. |
| **P5** | **Work week** default? | Mon–Sat working, Sunday off (common for Pakistani sites); org-configurable. Public holidays not modeled in v1. |
| **P6** | Weekly pay period **start day** default? | Monday (week Mon–Sun); org-configurable. |
