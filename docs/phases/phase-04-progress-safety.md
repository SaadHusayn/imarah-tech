# Phase 4 — Progress, DPR & Safety (manual)

**Goal:** site manager updates task progress, writes daily progress reports with auto-filled manpower and materials, logs safety violations and incidents. Everything works without CV.

**Target:** Day 5 · **Branch:** `feature/phase-4-progress-safety` · **Depends on:** Phases 1, 2, 3

## Scope

PRG-01…07; SAF-01…05; BR-PRG-1, 2; BR-SAF-1.

## Tasks

### Backend
- [ ] Migration `0005_progress_safety`: progress_updates, progress_update_photos, daily_reports, dpr_issues, dpr_photos, safety_violations, safety_incidents, incident_workers, incident_photos.
- [ ] **progress**: progress updates (date rules, is_late, contradiction warning, update cached `tasks.progress_pct` + status), rollup endpoint (milestone %, project %, overdue, on-track).
- [ ] **DPR**: GET prefilled draft for date (manpower from attendance, materials from consumed transactions, task updates that day), PUT draft, submit (snapshot manpower/materials, lock), reopen (OA, reason, audit), photos, list with missing dates.
- [ ] **safety**: violations (manual create, list/filter, PATCH status + tag worker → derive contractor + audit), incidents CRUD + workers + photos, safety summary (compliance % = 1 − distinct violating workers / present headcount per day; by type/contractor; repeat offenders; days since last incident).

### Frontend
- [ ] Project → Progress tab: milestone/task tree with progress bars, project % + on-track badge, overdue highlight, "update progress" dialog (slider, date, note, photos).
- [ ] DPR: calendar/list with missing-day markers, DPR form (mobile-first: summary, weather, issues repeater, photos, auto sections read-only), submit/reopen.
- [ ] Project → Safety tab: violations list (snapshot thumbnails, status chips, anonymous filter), violation detail (image, tag worker picker, status actions), manual violation form, incidents list + form, safety summary cards.

### Tests
- [ ] Rollup math (weights), latest-effective-date rule, late flag, contradiction warning.
- [ ] DPR prefill accuracy from attendance + materials; submitted DPR locked; reopen audited.
- [ ] Violation tagging sets contractor; CT sees only own workers' violations.

## Deliverables

SM updates 3 tasks → project % moves; writes today's DPR with auto manpower; logs a manual "no helmet" violation and a near-miss incident; safety cards update.

## Stretch

PRG-08 Gantt (C) · SAF-06 PPE issuance (C).
