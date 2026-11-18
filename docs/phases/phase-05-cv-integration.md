# Phase 5 — CV Integration

**Goal:** real CV ingestion endpoints per `cv-spec-for-ayaan.md`; CV attendance appears on the daily sheet with review flags; CV safety events become violations with snapshots. Demoable with the mock CV script even if Ayaan's service is not ready.

**Target:** Day 5–6 · **Branch:** `feature/phase-5-cv` · **Depends on:** Phases 2, 4 · **Status:** ✅ done (2026-11-18), browser click-through pending

## Scope

CVI-01…07; ATT-05…07; BR-ATT-3…6; NFR-04, NFR-07.

## Tasks

### Backend
- [x] Migration `0006_cv_integration`: cv_devices, cv_device_projects, cv_cameras, cv_enrollment_failures, cv_sightings (+ direction, applied, note), cv_closed_days; org threshold data fix (D-049).
- [x] Device management: create (generate `cvk_<prefix>_<secret>`, store hash), list, patch, rotate key; `current_cv_device` dependency.
- [x] `/integrations/cv/config` (project settings from org settings + PPE requirements).
- [x] `/integrations/cv/heartbeat` (upsert cameras, store failures, last_seen).
- [x] `/integrations/cv/projects/{pid}/workers` (delta by `updated_since` over worker/assignment/photo changes; enroll flags) + `/workers/{id}/photo`.
- [x] `/integrations/cv/attendance-events`: per-event validation, idempotent insert into cv_sightings, accept/flag (BR-ATT-3), live upsert attendance record (check_in = min, check_out = max, source cv, flags) unless manual record exists.
- [x] `/integrations/cv/safety-events`: multipart, store snapshot/face crop files, idempotent violation insert, derive contractor, notification hook.
- [x] Jobs: in-process loop (15 min, 7-day catch-up) for `attendance_close_day`; camera offline computed at read time (3 min); `/internal/jobs/attendance-close-day/run`.
- [x] ~~`scripts/mock_cv.py`~~ → replaced by the **real CV station** running Ayaan's model (`services/cv-station`, see `../cv-station.md`) + `scripts/dummy_ppe.py` for safety events (D-053).

### Frontend
- [x] Settings → CV devices: list, create (show key once + copy), rotate, revoke, project assignment.
- [x] Attendance sheet: "CV" badge + confidence, flagged rows on top with reasons, override → manual.
- [x] Sightings drawer per worker/day.
- [x] Project cameras status widget (online/offline, last seen).
- [x] Enrollment failure warning ("Retake photo") on the project attendance tab + station screen (worker profile link).

### Tests
- [x] API key auth (valid, revoked, wrong project → 403).
- [x] Idempotency: same event_id twice → `duplicate`.
- [x] Check-in/out from multiple sightings, low confidence flagged not applied, manual record not overwritten.
- [x] End-of-day: thresholds → present/half/absent; single sighting flag; idempotent re-run.
- [x] Worker delta sync correctness (consent off → excluded / removal signal).

## Deliverables

Run `mock_cv.py` → daily sheet fills with CV rows, flagged ones on top → SM overrides one → end-of-day job marks absentees → safety tab shows CV violations (identified + anonymous) with snapshots.

## Implementation notes

- Ayaan's `face-attendance` repo = library (no HTTP). Pinned as submodule; wrapped by our station service. Differences and decisions: `../cv-station.md` §2, D-049…D-053.
- Web: **Settings → CV devices** (admin), **/station** kiosk page (laptop webcam, ENTRY/EXIT toggle, big feedback, recent list), attendance tab CV strip (cameras, retake photo), CV badge with score, review flags sorted on top, camera-scans drawer, project Settings → "Face attendance" switch.
- Sheet save no longer converts untouched CV rows to manual.

## Verification log (2026-11-18)

| Check | Result |
|---|---|
| ruff · mypy (94 files) | clean |
| pytest API | 128 passed (7 new in `test_cv.py`) |
| alembic 0006 round-trip + check | OK, no drift |
| station: ruff · pytest | clean · 5 passed |
| Ayaan's suite with real buffalo_l | 80 passed, 3 skipped |
| eslint · tsc · vitest (13) · next build | clean |
| E2E real model (`e2e_phase5.py`) | all ✓ (see `../cv-station.md` §5) |

## Coordination

- Share real endpoint URL + test API key with Ayaan; run the 10 end-to-end scenarios from `cv-spec-for-ayaan.md §9` together when his service is ready.
