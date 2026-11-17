# Phase 1 — Projects, Contractors, Workforce

**Goal:** an org admin can set up projects with milestones/tasks, onboard contractors with contracts and payments, and register workers (direct or contractor-supplied) with wages and project assignments.

**Target:** Day 2–3 · **Branch:** `feature/phase-1-projects-workforce` · **Depends on:** Phase 0 · **Status:** ✅ done (2026-11-17), browser click-through pending

## Scope

PRJ-01…06, CON-01…05, WRK-01…05; BR-CT-1, BR-TEN-1; permission matrix rows for these resources.

## Tasks

### Backend
- [x] Migration `0002_projects_contractors_workforce`: projects, project_members, project_ppe_requirements, milestones, tasks, contractors, contracts, contractor_payments, workers, worker_wage_rates, worker_assignments (`btree_gist` exclusion: no overlapping assignments), `users.contractor_id` FK (unique). Round-trip + `alembic check` clean.
- [x] **projects**: CRUD (OA), archive, members PUT (OA; only SM/VW users), PPE requirements (OA/SM), milestones (weights ≤ 100, `weights_valid` flag), tasks (milestone/contract must belong to the project, cancelled contracts rejected, `is_overdue`, CT sees only tasks on own contracts).
- [x] `projects/access.py`: `project_ids_for` / `get_project(write=…)` — OA all; SM/VW by membership; CT derived from non-cancelled contracts; out of scope → 404. `/me.project_ids` filled.
- [x] **contractors**: CRUD (OA/SM), CNIC normalised + unique per org, firm needs company name, archive blocked with active contracts, `POST /contractors/{id}/login` (OA, one login per contractor), contracts CRUD (OA/SM on own projects) with paid/balance, archive blocked when paid, payments (OA only, audited, archive recalculates balance, none on cancelled contracts).
- [x] **workforce**: workers CRUD (OA/SM any; CT own, `contractor_id` forced), CNIC normalised + unique among non-archived, initial wage on create, wage history + `rate_on(worker, day)`, photo upload (`photo_updated_at` for CV sync), consent timestamp, assignments (overlap → `ASSIGNMENT_OVERLAP`, not before project start, CT needs an **active** contract), end assignment, archive (status `left`, ends/removes open assignments).
- [x] Viewer: `WorkerLimitedOut` (no CNIC, phone, wage, payment account), only workers currently on their projects; no access to contractors, contracts, wages.

### Frontend
- [x] Nav: Projects, Workers, Contractors (OA/SM/CT).
- [x] Projects: card list with search/status, create/edit dialog (OA), project shell with route tabs — Overview (stats, details, plan summary), Plan (milestones + tasks, weights warning, overdue badges, progress bars), Workers (assigned today, assign from pool), Contracts (totals, create/edit, payments sheet), Settings (details, PPE, team members, archive).
- [x] Contractors: list (search/status, worker count, login badge), create/edit dialog, detail page (details, ledger, contracts with payments sheet, create login with one-time password, crew). Contractor users land straight on their own page.
- [x] Workers: list with filters (search, project, employer/direct, trade, status), add-worker page, profile (photo upload with camera capture, consent indicator, details, current project + history, end assignment, wage history + change wage, archive), edit form.
- [x] Project switcher in topbar — *deferred* (Projects page + tabs cover navigation; revisit in Phase 6 polish).

### Tests (API: 62 total, 30 new)
- [x] Rate resolver incl. mid-period change; duplicate effective date.
- [x] Assignment overlap rejected (DB exclusion → 409); end + reassign works; not before project start.
- [x] CT: own worker only, contractor_id forced, cannot move employer, needs active contract to assign.
- [x] SM: unassigned project → 404, cannot create/edit projects, can manage plan/PPE on own project, assigns only to own projects, contracts limited to own projects, cannot record payments.
- [x] VW: reads plan, cannot write; limited worker fields; no contractors/contracts/wages.
- [x] Contract balance, payment archive, cancelled-contract guard, archive guards.
- [x] Milestone weight cap + edit excludes own weight; task link validation; overdue filter; archive cascades.
- [x] Tenancy isolation for projects, milestones, contractors, contracts, workers, assignments (+ cross-org linking attempts).

## Verification log (2026-11-17)

| Check | Result |
|---|---|
| `ruff`, `ruff format --check`, `mypy app` | ✅ clean |
| `pytest` (real Postgres) | ✅ 62 passed |
| Alembic 0002 upgrade/downgrade/upgrade, `alembic check` | ✅ |
| Web `eslint`, `next typegen && tsc`, `vitest` | ✅ clean, 13 passed |
| `next build` | ✅ (dynamic routes = Partial Prerender) |
| E2E via Next proxy, 4 roles (OA/SM/VW/CT): project + milestones = 100%, members, `/me.project_ids`, PPE, contractor + contract, SM payment 403, OA payment → balance, contractor login, CT adds + assigns own worker, SM direct hire, project headcount, CT crew isolation, VW limited fields + contracts 403, 11 pages 200 | ✅ 26/26 |
| Visual click-through in a browser | ⏳ Saad |

## Deliverables

- [x] Admin creates project, milestones/tasks, contractor with contract + payment, workers (mixed), assigns them; contractor logs in and sees only own workers.

## Stretch

- [ ] WRK-06 photo quality hints (basic hint + camera capture done; face-detection check comes from CV enrollment failures in Phase 5).
- [ ] WRK-07 CSV import (C).
- [ ] Demo seed data — moved to Phase 7 (`seed_demo.py`).
