# Phase 5 — CV Integration

**Goal:** real CV ingestion endpoints per `cv-spec-for-ayaan.md`; CV attendance appears on the daily sheet with review flags; CV safety events become violations with snapshots. Demoable with the mock CV script even if Ayaan's service is not ready.

**Target:** Day 5–6 · **Branch:** `feature/phase-5-cv` · **Depends on:** Phases 2, 4

## Scope

CVI-01…07; ATT-05…07; BR-ATT-3…6; NFR-04, NFR-07.

## Tasks

### Backend
- [ ] Migration `0006_cv`: cv_devices, cv_device_projects, cv_cameras, cv_enrollment_failures, cv_sightings.
- [ ] Device management: create (generate `cvk_<prefix>_<secret>`, store hash), list, patch, rotate key; `current_cv_device` dependency.
- [ ] `/integrations/cv/config` (project settings from org settings + PPE requirements).
- [ ] `/integrations/cv/heartbeat` (upsert cameras, store failures, last_seen).
- [ ] `/integrations/cv/projects/{pid}/workers` (delta by `updated_since` over worker/assignment/photo changes; enroll flags) + `/workers/{id}/photo`.
- [ ] `/integrations/cv/attendance-events`: per-event validation, idempotent insert into cv_sightings, accept/flag (BR-ATT-3), live upsert attendance record (check_in = min, check_out = max, source cv, flags) unless manual record exists.
- [ ] `/integrations/cv/safety-events`: multipart, store snapshot/face crop files, idempotent violation insert, derive contractor, notification hook.
- [ ] Jobs: scheduler setup, `attendance_close_day` (BR-ATT-5 for `cv_enabled` projects), `camera_offline_check`, catch-up on startup, `/internal/jobs/{name}/run`.
- [ ] `scripts/mock_cv.py`: simulates a day (arrivals, departures, low-confidence, single sighting, safety events with sample images) against real API.

### Frontend
- [ ] Settings → CV devices: list, create (show key once + copy), rotate, revoke, project assignment.
- [ ] Attendance sheet: "CV" badge + confidence, flagged rows on top with reasons, override → manual.
- [ ] Sightings drawer per worker/day.
- [ ] Project cameras status widget (online/offline, last seen).
- [ ] Worker profile: enrollment failure warning ("retake photo").

### Tests
- [ ] API key auth (valid, revoked, wrong project → 403).
- [ ] Idempotency: same event_id twice → `duplicate`.
- [ ] Check-in/out from multiple sightings, low confidence flagged not applied, manual record not overwritten.
- [ ] End-of-day: thresholds → present/half/absent; single sighting flag; idempotent re-run.
- [ ] Worker delta sync correctness (consent off → excluded / removal signal).

## Deliverables

Run `mock_cv.py` → daily sheet fills with CV rows, flagged ones on top → SM overrides one → end-of-day job marks absentees → safety tab shows CV violations (identified + anonymous) with snapshots.

## Coordination

- Share real endpoint URL + test API key with Ayaan; run the 10 end-to-end scenarios from `cv-spec-for-ayaan.md §9` together when his service is ready.
