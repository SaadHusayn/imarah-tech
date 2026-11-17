# Phase 6 — Dashboards, Reports, Notifications

**Goal:** role-specific dashboards, the R1–R9 reports with PDF/CSV, and in-app notifications from scheduled scans.

**Target:** Day 6 · **Branch:** `feature/phase-6-dashboards-reports` · **Depends on:** Phases 2–5

## Scope

DSH-01…03; RPT-01…09 (R1–R6, R9 = M; R7, R8 = S); NTF-01.

## Tasks

### Backend
- [ ] `/dashboard` per role: OA (projects overview, today's headcount, labour + material cost vs budget, alerts), SM (assigned projects today), CT (own workers, attendance today, contract balances, violations), VW (progress, safety).
- [ ] `/projects/{pid}/overview` (DSH-02).
- [ ] **reports** module: read queries for R1–R9; CSV writer; PDF templates for R2, R3 (done in Phase 2), R6, R9.
- [ ] **notifications**: model endpoints (list, read, read-all); job scans: insurance expiry, low stock, overdue tasks, missing DPR (+ new violation and camera offline hooks from Phase 5); recipients = OA + project SMs (+ CT for own items); dedupe keys.

### Frontend
- [ ] Dashboard pages per role: stat tiles, charts (Recharts: attendance trend, cost vs budget, progress over time, violations by type), alerts list.
- [ ] Project Overview tab (DSH-02).
- [ ] Reports page: report picker → filters → table preview → Download PDF / CSV.
- [ ] Notifications bell (unread count polling every 60 s), dropdown, notifications page.

### Tests
- [ ] Report numbers match source data on seeded fixtures (attendance totals, payroll sums, stock, ledger).
- [ ] Report scoping per role (CT sees only own).
- [ ] Notification jobs idempotent (dedupe).

## Deliverables

Each demo role logs in and lands on a meaningful dashboard; project summary PDF downloads with org logo; bell shows expiring insurance + low stock.

## Stretch

R7/R8 exports · DSH-03 contractor dashboard polish.
