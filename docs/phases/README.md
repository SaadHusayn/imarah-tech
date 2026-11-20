# Implementation Phases — Module 2

| | |
|---|---|
| **Status** | Draft v0.1 — awaiting sign-off |
| **Window** | 2026-11-18 → 2026-11-24 (demo) — tentative |
| **Inputs** | `02-requirements.md`, `03-architecture.md`, `04-data-model.md`, `05-api-contract.md`, `cv-spec-for-ayaan.md` |

## Strategy

- **Vertical slices:** each phase delivers backend + DB + UI + tests for its features, so something demoable exists after every phase.
- **Must first:** phases list **M** items in the main checklist; **S/C** items sit in a "stretch" list and are cut first if behind.
- **Foundation is non-negotiable:** auth, tenancy, permissions, and conventions are built once, properly, in Phase 0 — every later phase depends on them.
- **Ayaan unblocked early:** mock CV backend ships in Phase 0.

## Phase map

| # | Phase | Target day | Depends on | Key FRs |
|---|---|---|---|---|
| 0 | [Foundation](phase-00-foundation.md) | Day 1–2 (18–19 Nov) | — | AUTH-01…06, ORG-01, X-01…05, CVI-07 (mock backend) |
| 1 | [Projects, contractors, workforce](phase-01-projects-workforce.md) | Day 2–3 (19–20 Nov) | 0 | PRJ-*, CON-*, WRK-01…05 |
| 2 | [Attendance & payroll](phase-02-attendance-payroll.md) | Day 3–4 (20–21 Nov) | 1 | ATT-01…04, ATT-08, PAY-* |
| 3 | [Materials & insurance](phase-03-materials-insurance.md) | Day 4–5 (21–22 Nov) | 1 | MAT-*, INS-* |
| 4 | [Progress, DPR & safety](phase-04-progress-safety.md) | Day 5 (22 Nov) | 1, 2, 3 | PRG-*, SAF-* |
| 5 | [CV integration](phase-05-cv-integration.md) | Day 5–6 (22–23 Nov) | 2, 4 | CVI-*, ATT-05…07 |
| 6 | [Dashboards, reports, notifications](phase-06-dashboards-reports.md) | Day 6 (23 Nov) | 2–5 | DSH-*, RPT-*, NTF-01 |
| 7 | [Hardening, deploy, demo](phase-07-deploy-demo.md) | Day 7 (24 Nov) | all | NFR-*, deployment |
| 8 | [Site monitoring: safety gear + materials cameras, one repo](phase-08-site-monitoring.md) | after 7 (✅ 20 Nov) | 3, 4, 5 | SAF-*, MAT-*, CVI-* (Hadi's models) |

Phases 3 and 4 can overlap with 2 if blocked.

## Workflow per phase

1. Branch `feature/phase-N-<name>` from `main`.
2. Order inside a phase: **migration → models → repository → service (+ unit tests) → router (+ API tests) → regenerate TS client → UI → manual check**.
3. Small commits (Conventional Commits). PR → CI green → merge to `main`.
4. Update phase file checkboxes + `decisions/decision-log.md` if anything changes.

## Global Definition of Done (every phase)

- [ ] Migration applies cleanly on empty DB and on previous phase's DB.
- [ ] Every new endpoint: role + project-scope + tenant checks; covered by at least one allowed and one forbidden test.
- [ ] Business rules from `02-requirements.md §6` used in the phase have unit tests.
- [ ] Tenant isolation test extended for new resources.
- [ ] OpenAPI types regenerated; web builds with no type errors.
- [ ] UI works at 360 px width for site-manager screens; light + dark checked.
- [ ] `ruff`, `mypy`, ESLint, tests pass in CI.
- [ ] Seed script extended with demo data for the new features.
- [ ] Phase checklist updated; deviations logged.

## Risk note (honest)

Seven days for this scope is tight for one developer. Cut order if behind: **C items → S items → Gantt / PPE issuance / bulk import → R7/R8 exports → notifications (keep dashboard alerts)**. Never cut: auth, tenancy, permissions, attendance, payroll, materials, progress, CV ingestion.
