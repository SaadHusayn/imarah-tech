# Phase 2 — Attendance & Payroll

**Goal:** site manager marks daily attendance on a phone in under 2 minutes; contractor/manager generates, reviews, finalizes, and marks payroll paid, with payslip PDF and CSV.

**Target:** Day 3–4 · **Branch:** `feature/phase-2-attendance-payroll` · **Depends on:** Phase 1 · **Status:** ✅ done (2026-11-18), browser click-through pending

## Scope

ATT-01…04, ATT-08; PAY-01…06; BR-ATT-1, 2, 6 (manual), 7, 8; BR-PAY-1…9.

## Tasks

### Backend
- [x] Migration `0003_attendance_payroll`: attendance_records (unique worker/project/day, times ordered, OT 0–24, source, flags, `locked_by_run_id`), payroll_runs (+ `attendance_hash`), payroll_lines (gist exclusion on worker + **project** + period), payroll_line_items (`auto` flag), worker_advances.
- [x] **attendance**: sheet GET (workers assigned that day, existing records in local HH:MM, defaults from org shift, lock state, summary; contractor sees own crew read-only; viewer sees counts only), bulk PUT (one transaction; no future dates, not before project start, assigned-on-date check, locked → 409; absent/leave clear times + OT; CV rows overridden → `manual` + audit), range query (≤ 62 days).
- [x] **payroll/calc.py** — pure, unit-tested maths: periods (weekly with week start / calendar month), daily vs monthly (salary ÷ working days in month), leave paid only for monthly, OT = hours × hourly × multiplier, rate per day from wage history, half-up rounding, advance recovery oldest-first keeping net ≥ 0.
- [x] **payroll service**: scope from role (contractor → own crew, OA/SM → direct hires), overlap guard, generate/regenerate (keeps manual items, recomputes auto recoveries), items, submit → review → finalize (period ended, fingerprint unchanged, locks attendance, books advances) → mark paid per line → run `paid`; delete draft/review; SM/OA view contractor runs read-only.
- [x] Advances endpoints (payroll owner only).
- [x] Payslip PDF (Jinja + WeasyPrint, org logo embedded, daily breakdown, signature lines) and run CSV (UTF-8 BOM for Excel).

### Frontend
- [x] **Attendance tab** (mobile-first): day picker with prev/next/today, everyone defaults to Present, big P/A/½/L buttons, expandable times/OT/note, search + employer filter, all-present/all-absent, lock and CV badges, sticky summary + "Save day".
- [x] **Payroll tab**: runs list, "New payroll run" (any date in period), run view with Recalculate / Submit / Finalize (confirmation shows net + missing days) / CSV / Delete, totals, **missing-attendance warning**, per-worker sheet (day grid, items add/remove, mark paid, payslip download).
- [x] Worker profile: Advances card for the payroll owner.
- [ ] Attendance month grid per worker — stretch, not done.

### Tests (API: 95 total, 33 new)
- [x] Payroll maths: 17 unit tests (periods, working days, daily/monthly, leave, OT, mid-period rate change, rounding, unmarked vs day off, settle/advances/negative).
- [x] Attendance: save + read, audit only on real change, date rules, time validation, assigned-on-date listing, contractor read-only + 403 on save, viewer summary only, range query.
- [x] Payroll lifecycle: generation, overlap, adjustments + negative guard, advance recovery + regenerate keeps bonus, review gate, stale fingerprint, finalize locks attendance + books advance, immutability, mark paid → run paid, payslip PDF, CSV, open period guard, contractor scope + SM read-only, viewer/outsider/other-org isolation, worker moving projects mid-week.

## Verification log (2026-11-18)

| Check | Result |
|---|---|
| `ruff`, `mypy app` | ✅ clean |
| `pytest` | ✅ 95 passed |
| Alembic 0003 round-trip + `alembic check` | ✅ |
| Web `eslint`, `tsc`, `vitest`, `next build` | ✅ |
| E2E via Next proxy: 3 workers (daily, monthly, contractor), 6 days attendance, contractor 403 on marking, direct run (daily 12,900 · monthly 6 × 78,000/25 = 18,720), advance recovery, bonus, review → finalize, attendance locked, all paid → run paid, payslip PDF (visually checked) + CSV, contractor run 9,900 for own crew only, SM read-only on it, 4 pages 200 | ✅ 20/20 |
| Visual click-through in a browser | ⏳ Saad |

## Bugs caught by tests during this phase
- Identical re-save of attendance was audited (`"0"` vs `"0.0"` overtime) → normalised.
- A rejected deduction stayed pending in the session and broke the next action → explicit rollback.
- Time-based staleness check never fired inside one DB transaction → replaced by attendance fingerprint.
