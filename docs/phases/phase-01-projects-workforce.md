# Phase 1 — Projects, Contractors, Workforce

**Goal:** an org admin can set up projects with milestones/tasks, onboard contractors with contracts and payments, and register workers (direct or contractor-supplied) with wages and project assignments.

**Target:** Day 2–3 · **Branch:** `feature/phase-1-projects-workforce` · **Depends on:** Phase 0

## Scope

PRJ-01…06, CON-01…05, WRK-01…05; BR-CT-1, BR-TEN-1; permission matrix rows for these resources.

## Tasks

### Backend
- [ ] Migration `0002_projects_workforce`: projects, project_members, project_ppe_requirements, milestones, tasks, contractors, contracts, contractor_payments, workers, worker_wage_rates, worker_assignments (+ `btree_gist` exclusion constraint).
- [ ] **projects** module: CRUD, members PUT, PPE requirements, milestones (weights validation), tasks.
- [ ] Complete `require_project_access`: OA all; SM/VW via members; CT via contracts (status ≠ cancelled).
- [ ] **contractors** module: contractors CRUD, `POST /contractors/{id}/login` (CT user linked), contracts CRUD (task.contract must be same project), payments (OA only), balance computation.
- [ ] **workforce** module: workers CRUD (CNIC format + unique per org), photo upload (sets `photo_updated_at`), wage rates (history; current rate resolver `rate_on(worker, date)`), assignments (overlap → `ASSIGNMENT_OVERLAP`; CT only own workers to contracted projects), worker summary (stub sections filled later).
- [ ] VW response schemas without CNIC/phone/wages (P2).

### Frontend
- [ ] Projects: list, create/edit form (map lat/lng optional input), project layout with tabs (Overview, Workers, Attendance, Payroll, Materials, Progress, Safety, Insurance, Reports — later tabs placeholder), members & PPE settings.
- [ ] Milestones & tasks: list with weights total indicator, create/edit dialogs.
- [ ] Contractors: list, create/edit, "create login" (shows temp password), detail page with contracts and ledger.
- [ ] Contracts: create/edit, payments list + add payment (OA).
- [ ] Workers: list with filters, create/edit form (photo upload with guidance, consent checkbox, wage type + rate), profile page (details, wage history, assignments, add assignment).
- [ ] Project switcher in topbar.

### Tests
- [ ] Rate resolver incl. mid-period change.
- [ ] Assignment overlap rejected (DB + service).
- [ ] CT: can create own worker, cannot edit other contractor's worker, cannot assign to non-contracted project.
- [ ] SM cannot see unassigned project (404); VW cannot write.
- [ ] Contract balance.
- [ ] Tenancy isolation for all new resources.

## Deliverables

Admin creates project "Gulshan Tower", adds milestones/tasks, contractor "Rashid Builders" with contract + payment, 10 workers (mixed), assigns them; contractor logs in and sees only own workers.

## Stretch

WRK-06 photo quality hints · WRK-07 CSV import (C).
