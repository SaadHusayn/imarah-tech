# Phase 6 — Dashboards, Reports, Notifications

**Goal:** role-specific dashboards, the R1–R9 reports with PDF/CSV, and in-app notifications from scheduled scans.

**Target:** Day 6 · **Branch:** `feature/phase-6-dashboards-reports` · **Depends on:** Phases 2–5 · **Status:** ✅ done (2026-11-18), browser click-through pending

## Scope

DSH-01…03; RPT-01…09 (R1–R6, R9 = M; R7, R8 = S); NTF-01.

## Tasks

### Backend
- [x] `/dashboard` per role: OA (projects overview, today's headcount, labour + contractor + material cost vs budget, alerts), SM (member projects, same shape), CT (own workers, crew on site today, contract balances, crew violations), VW (progress, safety; no money).
- [x] `/projects/{pid}/overview` (DSH-02): attendance today, progress + on-track, safety (30 d), low stock, expiring insurance, uninsured count, cost, 14-day attendance trend, progress-over-time series.
- [x] **reports** module (`app/modules/reports`): read queries for R1, R2, R4–R9 reusing the owning services for scoping; CSV writer (UTF-8 BOM); PDF templates `payroll_summary.html` (R2, landscape), `progress.html` (R6), `project_summary.html` (R9) with inline SVG charts. R3 = existing payslip PDF.
- [x] **notifications**: list (`?unread`), unread count, read, read-all; scans for insurance expiring/expired, low stock, overdue tasks, missing DPR, station offline; new-violation hook on manual + CV violations; recipients = OA + project SMs (+ CT for own items); dedupe keys (D-055).
- [x] Jobs loop: CV end-of-day close + notification scans every 15 min in-process; `POST /internal/jobs/notifications-scan/run` for cron.

### Frontend
- [x] Dashboard page per role: stat tiles, workers-on-site trend (stacked bars), cost vs budget per live project, violations by type, projects list with progress vs time, alerts (unread notifications), contractor's contracts.
- [x] Project Overview tab (DSH-02) with progress-over-time and attendance charts, "needs attention" list, cost vs budget, **Summary PDF** button (OA/SM).
- [x] Reports page (`/reports`): report picker (role-filtered) → filters (project, dates, contractor, status, pay run) → on-screen preview → Download PDF / CSV. Payslips (R3) listed per worker of the chosen run.
- [x] Notifications bell in the top bar (unread badge, polls every 60 s, latest 8, mark all read), `/notifications` page with All/Unread and paging.

### Tests
- [x] Report numbers match source data (attendance totals/man-days/OT, ledger agreed/paid/balance, material period movements, cost breakdown, progress series replay).
- [x] Report scoping per role (CT own crew only, VW totals only / 403 on money reports, other org 404).
- [x] Notification scans idempotent (second run creates nothing; low stock re-arms after a receipt); violation notifies OA, SM and the contractor, never the viewer.

## Deliverables

Each demo role logs in and lands on a meaningful dashboard; project summary PDF downloads with org logo; bell shows expiring insurance + low stock.

## Stretch

R7/R8 exports ✅ (CSV) · DSH-03 contractor dashboard polish ✅ (contracts list + crew tiles).

## Notes (settled in code)

- Labour cost counts only finalized/paid **direct** payroll; contractor crews are paid by their contractor, so the org's cost there is the contract payments (D-054).
- Dashboard "alerts" are simply the user's unread notifications — one source of truth (D-054).
- Chart colours: `--chart-1…5` now hold a validated categorical palette with dark-mode steps (D-056).
- `CV_CLOSE_DAY_INTERVAL_MINUTES` was renamed `BACKGROUND_JOBS_INTERVAL_MINUTES` (D-055).

## Verification log (2026-11-18)

| Check | Result |
|---|---|
| `make lint` (ruff, mypy 103 files, eslint, tsc, station ruff) | clean |
| API pytest | 135 passed (7 new in `tests/test_reports.py`) |
| Web vitest · station pytest | 13 passed · 5 passed |
| `alembic check` | no changes (notifications table existed since Phase 0) |
| `next build` | OK (`/reports`, `/notifications` static) |
| E2E `scratchpad/e2e_phase6.py` against dev API + web | ALL OK — scan made insurance 1, low stock 1, overdue 1, missing DPR 3; unread 7; dashboard/overview costs (contractors 250 000 + materials 140 000 = 7.8 % of budget); all 7 reports JSON + CSV/PDF; pages 200 |
| PDF visual check (R6, R9) | tiles, cost table, progress line vs plan, milestone bars, workforce bars render correctly |
