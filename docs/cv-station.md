# CV Station — how Ayaan's face-attendance model is wired into Module 2

**Status:** working end-to-end on the dev machine (2026-11-18) with the real `buffalo_l` model.
**Code:** `services/cv-station/` · Ayaan's code lives in this repo at `ml/face-attendance/` (copied from his repo at commit `3e575af`, D-060; was a git submodule until Phase 8).
Safety gear + materials (Hadi's models, Phase 8): [`cv-site-monitoring.md`](cv-site-monitoring.md).

## 1. What Ayaan's repo is

A Python **library**, not a service (his `specs.md` v1.4, "HTTP API not built yet"):

| Module | Does |
|---|---|
| `insightface_engine.py` | InsightFace `buffalo_l` detection + 512-d embedding (working choice) |
| `face_engine.py` | YuNet + SFace (fast baseline) |
| `enrollment_store.py` | SQLite face templates keyed by **our** `worker_id` |
| `recognition.py` | matched / unknown / uncertain (cosine; match + unknown threshold + margin) |
| `attendance.py` | entry/exit **sessions** with sliding cooldown, anomalies, day-end INCOMPLETE |
| `service.py` | `enroll()` and `process(image, mode, now)`; rejects no-face / multi-face; N-frame confirmation |

## 2. Where it differs from our spec v1.0 — and what we did

| Spec v1.0 said | Ayaan's code does | Resolution |
|---|---|---|
| CV service pulls workers + photos, pushes events (HTTP) | No HTTP, no sync | We built the **station service** around his library (§3). His code is unchanged. |
| Send every sighting, throttled 60 s; backend derives in/out (A3, A7) | Keeps its own entry/exit sessions; user toggles Entry/Exit | Station sends an event **only when his logic opens or closes a session**, tagged `direction: entry/exit` (spec v1.1, additive). Backend still owns the daily record, statuses, payroll. |
| `id_confidence` 0–1, threshold 0.80 | Raw cosine; same person ≈ 0.55–0.95, strangers < 0.3 | Thresholds now on the cosine scale, pushed from org settings via `/config` (default match 0.45, unknown 0.25, margin 0.10). D-049. |
| Largest face only (A1) | Several faces → reject with "one person at a time" (his D20) | Kept his rule; screen tells the worker. |
| One frame is enough | N consecutive matching frames within T s (his D23) | Kept (N=3, T=5 s from `/config`). |
| Liveness (SHOULD) | Not built | Events carry `liveness: not_checked`. |
| Laptop screen feedback | `live_test.py` OpenCV window (dev tool) | Web page `/station/attendance` (old `/station` redirects) uses the laptop webcam in the browser and posts frames to the local station. |

## 3. Runtime

```
 laptop webcam ─► browser /station/attendance ─frames (JPEG, ~2–4/s)──► CV station :8200 (local)
                       ▲  "✓ Ali Khan — checked in 08:02"          │ Ayaan's FaceAttendanceService
                       └───────────── result JSON ─────────────────┤ (buffalo_l, templates.db, sessions.db)
                                                                   │ outbox.db (SQLite, retries, 7 days)
                                                                   ▼
                                          Backend /api/v1/integrations/cv/*  (X-API-Key)
                                          config · workers + photos · heartbeat · attendance-events
```

- **Gallery sync** every 5 min (+ "Sync" button): eligible = active, assigned today, consent, photo. Photo → `service.enroll()`. No face / several faces in the photo → reported in heartbeat → shown on the attendance tab as "Retake photo".
- **Frames:** `service.process(frame, mode, now)`. `opened` → entry event, `closed` → exit event, `no_open_session` (exit without entry) → exit event (backend flags *missing entry*). `pending_confirmation`, `ignored_repeat`, `entry_while_open`, unknown, uncertain, no face → nothing sent.
- **Day end:** station calls his `mark_incomplete_before(local midnight)`; backend job closes CV days for projects with face attendance on (present / half day by hours, missing exit flagged, unseen assigned workers absent; manual rows never touched).
- **Privacy:** photos are downloaded only by the station; embeddings stay in `services/cv-station/data/` on the laptop. Backend stores ids, times, scores.

## 4. Run it

```bash
make station-setup        # once: venv, deps (fixes the OpenCV clash per Ayaan's SETUP.md), buffalo_l (~275 MB), CPU torch
# web app → Settings → CV devices → Add device → copy key into services/cv-station/.env (IMARAH_CV_API_KEY)
make station              # :8200
# open http://localhost:3000/station/attendance on the laptop, allow the camera, pick ENTRY or EXIT
make dummy-ppe n=10       # fake safety-gear violations through the real API (no person needed)
```

## 5. Verified (2026-11-18)

| Check | Result |
|---|---|
| Ayaan's own suite in our venv, real `buffalo_l` | 80 passed, 3 skipped (need his private photos / SFace files) |
| Station tests (fake engine, mock backend) | 5 passed |
| E2E with real model (`e2e_phase5.py`): sync 2 workers from backend photos → entry ×3 (pending, pending, opened) → repeat ignored → exit closes → 2nd worker in → stranger *unknown* (score 0.02) → blank *no face* → sheet shows CV rows (score 0.93/0.94, missing-exit flag) → sightings → device online, 2 enrolled → 4 dummy PPE events with snapshots | all ✓ |

Test faces were cut from InsightFace's bundled sample image (`t1.jpg`), not team photos. **Thresholds are still placeholders** until Ayaan's own-footage calibration (his open item 6).

## 6. For Ayaan

- Your code now lives here in `ml/face-attendance/` (D-060: one repo, no submodules). Work on it in this repo (branch → PR); your old repo is no longer read. Your tests run with `make test`.
- Nice to have: a `pyproject.toml` (so we can `pip install` instead of `sys.path`), and your calibrated thresholds — we'll put them in org settings.
- If you want to own the station service itself, it is ~400 lines in `services/cv-station/station/`; the contract it uses is `cv-spec-for-ayaan.md` §6 v1.1.
- Your engine also names the person in safety-gear violations (`station/safety.py`, cv-spec S7).
