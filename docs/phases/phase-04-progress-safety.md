# Phase 4 — Progress, DPR & Safety (manual)

**Goal:** site manager updates task progress, writes daily progress reports with auto-filled manpower and materials, logs safety violations and incidents. Everything works without CV.

**Target:** Day 5 · **Branch:** `feature/phase-4-progress-safety` · **Depends on:** Phases 1, 2, 3 · **Status:** ✅ done (2026-11-18), browser click-through pending

## Scope

PRG-01…07; SAF-01…05; BR-PRG-1, 2; BR-SAF-1.

## Tasks

### Backend
- [x] Migration `0005_progress_safety`: progress_updates, progress_update_photos, daily_reports, dpr_issues, dpr_photos, safety_violations, safety_incidents, incident_workers, incident_photos.
- [x] **progress**: progress updates (date rules, is_late, contradiction warning, update cached `tasks.progress_pct` + status), rollup endpoint (milestone %, project %, overdue, on-track).
- [x] **DPR**: GET prefilled draft for date (manpower from attendance, materials from consumed transactions, task updates that day), PUT draft, submit (snapshot manpower/materials, lock), reopen (OA, reason, audit), photos, list with missing dates.
- [x] **safety**: violations (manual create, list/filter, PATCH status + tag worker → derive contractor + audit), incidents CRUD + workers + photos, safety summary (compliance % = 1 − distinct violating workers / present headcount per day; by type/contractor; repeat offenders; days since last incident).

### Frontend
- [x] Project → Progress tab: milestone/task tree with progress bars, project % + on-track badge, overdue highlight, "update progress" dialog (slider, date, note, photos).
- [x] DPR: calendar/list with missing-day markers, DPR form (mobile-first: summary, weather, issues repeater, photos, auto sections read-only), submit/reopen.
- [x] Project → Safety tab: violations list (snapshot thumbnails, status chips, anonymous filter), violation detail (image, tag worker picker, status actions), manual violation form, incidents list + form, safety summary cards.

### Tests
- [x] Rollup math (weights), latest-effective-date rule, late flag, contradiction warning.
- [x] DPR prefill accuracy from attendance + materials; submitted DPR locked; reopen audited.
- [x] Violation tagging sets contractor; CT sees only own workers' violations.

## Deliverables

SM updates 3 tasks → project % moves; writes today's DPR with auto manpower; logs a manual "no helmet" violation and a near-miss incident; safety cards update.

## Implementation notes

- Progress lives on the existing **Plan tab, renamed "Progress"**: rollup header (project % with a time-elapsed marker, on-track/behind badge, overdue count); tap a task's bar → update dialog (slider, quick 25/50/75/100, date ≤ today, note, photo); tap the task name → history sheet.
- Daily reports: `/projects/[id]/reports` (last 30 days, missing days flagged) and `/projects/[id]/reports/[date]`. Submitted reports show the frozen manpower/materials snapshot; admin reopens with a reason.
- Safety tab: summary tiles (30-day compliance, open violations/incidents, days since last injury), breakdowns by gear/employer/repeat offenders, violations list + detail sheet (tag worker, acknowledge/resolve/dismiss), log-violation dialog, incident dialog (open → investigating → closed; closed = read-only).
- Compliance per day = 1 − distinct violators ÷ people present (present + half day); each unidentified violation counts as one person; dismissed violations excluded (D-048).
- `GET /workers/{id}/violations` added for the worker profile (used in Phase 6).

## Verification log (2026-11-18)

| Check | Result |
|---|---|
| ruff · mypy (91 files) | clean |
| pytest | 121 passed (11 new: test_progress, test_safety) |
| alembic 0005 round-trip + check | OK, no drift |
| eslint · tsc · vitest (13) · next build | clean |
| E2E via Next proxy (`e2e_phase4.py`) | all ✓ — progress + photo, rollup, DPR prefill/save/photo/submit/reopen, violation tag/snapshot, incident, summary, 4 pages 200 |

## Stretch

PRG-08 Gantt (C) · SAF-06 PPE issuance (C).
