# Phase 2 — Attendance & Payroll

**Goal:** site manager marks daily attendance on a phone in under 2 minutes; contractor/manager generates, reviews, finalizes, and marks payroll paid, with payslip PDF and CSV.

**Target:** Day 3–4 · **Branch:** `feature/phase-2-attendance-payroll` · **Depends on:** Phase 1

## Scope

ATT-01…04, ATT-08; PAY-01…06; BR-ATT-1, 2, 6 (manual), 7, 8; BR-PAY-1…9.

## Tasks

### Backend
- [ ] Migration `0003_attendance_payroll`: attendance_records, payroll_runs, payroll_lines (+ period exclusion constraint), payroll_line_items, worker_advances.
- [ ] **attendance**: `GET /projects/{pid}/attendance/{date}` (assigned workers on date + records + defaults + lock state), `PUT` bulk upsert in one transaction (validate assignment, date rules, lock), range query.
- [ ] Audit log on edits of existing records.
- [ ] **payroll** service (pure calculation functions, heavily unit-tested):
  - period resolver from org settings (weekly/monthly, week_start, work_days)
  - per-day base by wage type (daily / monthly with working-day count)
  - OT amount, leave handling (P4), adjustments, advance recovery (FIFO, keep net ≥ 0)
  - `calc_breakdown` JSON
- [ ] Run lifecycle endpoints: create (generate), regenerate, submit-review, finalize (lock attendance via `locked_by_run_id`, update advances' recovered_amount), delete draft.
- [ ] Line items, mark-paid, advances endpoints.
- [ ] Scope rules: CT → scope `contractor` own workers only; OA/SM → scope `direct` (P3).
- [ ] Payslip PDF (Jinja + WeasyPrint, base print template with org logo); run CSV export.

### Frontend
- [ ] **Attendance sheet** (mobile-first): date picker (no future), contractor filter, search, "mark all present/absent", per-row status segmented control, in/out times (collapsible), OT input, summary bar, sticky Save, lock banner.
- [ ] Attendance history table (range, per worker).
- [ ] Payroll: runs list, "new run" dialog (period picker snapped to org period), run detail (lines table with breakdown drawer, add item, mark paid, status actions), payslip download, CSV export.
- [ ] Advances on worker profile.

### Tests
- [ ] Payroll unit tests: daily, monthly (Feb vs 31-day month), half-days, OT, mid-period rate change, leave, advances partial recovery, net < 0 error, rounding.
- [ ] Bulk attendance: not-assigned worker rejected, future date rejected, locked day → 409.
- [ ] Finalize locks attendance; overlapping run rejected.
- [ ] CT cannot create direct-scope run; SM cannot run contractor-scope run (P3).

## Deliverables

SM marks 7 days of attendance; contractor generates weekly run → adds bonus + advance recovery → finalizes → marks paid → downloads payslip; attendance for that week now locked.

## Stretch

Attendance month grid view per worker.
