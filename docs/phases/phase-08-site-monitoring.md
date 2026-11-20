# Phase 8 — Site monitoring: safety gear + materials cameras, one repo

**Goal:** Hadi's safety-gear and materials models run behind their own station pages on the laptop camera; safety violations reach the Safety tab for real (no more dummy), materials observations become **suggested consumptions** the site manager confirms. Ayaan's and Hadi's code move into this repo as normal folders — one repo, three contributors.

**Target:** after Phase 7 · **Branch:** `feature/phase-8-site-monitoring` · **Depends on:** Phases 3, 4, 5 · **Status:** 📝 plan — awaiting sign-off

**Source:** Hadi's repo `HadiAbbasIsDev/FYP-I` @ `8d6a5db` (explored 2026-11-20) · Ayaan's repo `face-attendance` @ `3e575af` (today a submodule).

## Decisions (D-060 … D-066, decision log)

| # | Decision | By |
|---|---|---|
| D-060 | **One repo, no submodules.** Ayaan's and Hadi's code become regular folders here; all three push to the same (private) repo. Copied at a pinned commit, not history-imported (keeps unknown history — e.g. face photos, the proposal PDF — out). Hadi's proposal PDF is **not** copied. | Saad |
| D-061 | **One page per camera role**, laptop camera, one at a time: `/station/attendance` (today's `/station`, old URL redirects), `/station/safety`, `/station/materials`. All talk to the one local station service (:8200, one device key); each model loads on first use. Later each fixed site camera gets a role + project and the station reads it instead of the browser — same pipeline. | Saad |
| D-062 | **Materials → ledger: suggest, SM confirms.** Camera never writes the ledger. Items/zones going *used* create a *suggested consumption*; SM/OA confirms (editable qty, date, task) → normal consumption transaction with all ledger rules, or dismisses. | Saad |
| D-063 | **Linking detections to catalogue materials: both.** Material gets an optional *camera label* (cement bags / bricks / …) + *units per item* (default 1); zones drawn on the station page can tie an area to a specific material, which overrides the label. Zones saved in the backend per project + camera. | Saad |
| D-064 | **Materials speed: Accurate / Fast toggle, default Accurate.** Accurate = trained YOLO + OWLv2 + CLIP (~8 s a frame on this laptop's CPU) with "Scan now"; Fast = trained YOLO + CLIP (~1 s). | Saad |
| D-065 | **Safety rules stay as spec'd** (cv-spec §4.3): tracker per person, violation only after helmet/vest missing ≥ `confirm_seconds` (5), cooldown per track+type `cooldown_minutes` (10), only items in the project's required PPE that the model can see (helmet, vest), *too far* people never judged, face ID via Ayaan's engine on the person crop when face ≥ `min_face_px`, else anonymous; annotated snapshot. Sent through the existing `/safety-events` — no backend contract change. | Claude (spec) |
| D-066 | **Station keeps tracking state on disk** (SQLite, like Ayaan's sessions) — Hadi's in-memory sessions are lost on restart; ids and present/used survive a restart. | Claude |

## Repo layout after this phase

```
ml/
  face-attendance/     Ayaan — his repo's tree (src/face_attendance, tests, specs.md, scripts)
  site-monitoring/     Hadi  — logic.py, models (PPE + materials weights), test_logic.py, bench/, docs/evaluation.pdf, his test app + page
services/cv-station/   glue: station API, engines, trackers, backend client, outbox (imports ml/*)
CODEOWNERS             ml/face-attendance → Ayaan, ml/site-monitoring → Hadi, rest → Saad
```

Hadi's inference code (today inside his `app.py`) is split into an importable `site_monitoring` package (`ppe.py`, `materials.py`, `logic.py`) so his test app and our station call the same functions. His test page + `/api/*` keep working for him.

## Tasks

### 0. Repo consolidation
- [ ] Remove submodule `services/cv-station/vendor/face-attendance` (`.gitmodules`, git config, module dir); copy Ayaan's tree @ `3e575af` to `ml/face-attendance/`; `station/vendor.py` imports from there.
- [ ] Copy Hadi's tree @ `8d6a5db` to `ml/site-monitoring/` **without** the proposal PDF; package the inference code; his `test_logic.py` runs in CI.
- [ ] `CODEOWNERS`, `CONTRIBUTING.md` (branch → PR → CI, who owns what, how to run each part); README + `docs/cv-station.md` updated; `make` targets no longer mention submodules.
- [ ] Model weights: Hadi's two used `.pt` files committed (22 + 19 MB, under GitHub's 100 MB limit); OWLv2/CLIP/buffalo_l still downloaded by `make station-setup` (not committed).
- [ ] **Saad:** create the private GitHub repo, push, invite Ayaan + Hadi (we have no remote today).

### 1. Station — shared
- [ ] Engines registry: `face` (existing), `ppe`, `materials` — lazy load, one inference at a time (lock), `/status` reports which are loaded + timing.
- [ ] Deps: CPU torch/torchvision, ultralytics, transformers added to station requirements + constraints (pinned); `make station-setup` installs the CPU wheels.
- [ ] Contract v1.2 (additive): camera role `materials`; heartbeat lists cameras per role.

### 2. Safety station (`/station/safety`)
- [ ] Station `POST /safety/frames` (~2 fps): PPE model + ultralytics ByteTrack ids → Hadi's `ppe_report` per person → per-track timers (confirm 5 s, cooldown 10 min, required PPE from config) → on confirm: face ID on the person crop (best frame), annotated snapshot (≤ 1280 px, ≤ 1 MB) → outbox → `/safety-events`.
- [ ] Response for the page: people boxes (green ok / amber pending with countdown / red violation / grey too far), recent sent violations.
- [ ] `dummy_ppe.py` kept for demos without a person, labelled DUMMY as today.

### 3. Materials station (`/station/materials`)
- [ ] Station `POST /materials/frames` (mode accurate/fast): Hadi's detectors + item/zone trackers with state in SQLite → diff vs last confirmed state → *used* events (per material, count) + current counts.
- [ ] Zones: draw on the live picture, name, optional material; `GET/PUT` via station → backend (device key).
- [ ] Observations sent on change (and at most every 5 min otherwise) through the outbox with a small annotated snapshot.

### 4. Backend
- [ ] Migration `0007_site_monitoring`: `materials.cv_label`, `materials.cv_units_per_item`; `cv_material_zones` (project, camera_id, zone key, name, box fractions, material_id?); `cv_material_observations` (event_id unique, project, camera, observed_at, counts JSON, snapshot file); `material_suggestions` (project, material, qty suggested, items, zone, observation, status pending/confirmed/dismissed, decided_by/at, transaction_id).
- [ ] Device-key endpoints: `GET/PUT /integrations/cv/projects/{pid}/material-zones?camera_id=`, `POST /integrations/cv/material-observations` (idempotent by event_id; maps labels → material by zone, else camera label; unknown labels stored, no suggestion). Config adds each project's materials with camera labels.
- [ ] User endpoints: `GET /projects/{pid}/materials/camera` (latest camera count per material vs ledger balance, zones + states, last snapshot), `GET .../material-suggestions`, `POST .../{id}/confirm` (qty, date, task → consumption txn via the materials service), `POST .../{id}/dismiss`. OA/SM only; CT/VW 403.
- [ ] Notifications: new suggestion → OA + project SMs (dedupe per suggestion); zone emptied (*used*).

### 5. Web app
- [ ] `/station` → tabs Attendance | Safety | Materials (shared camera, project picker, station status); `/station` redirects to `/station/attendance`.
- [ ] Safety page: live overlay, pending countdown, sent-violation list with snapshot thumbs.
- [ ] Materials page: zone drawing + material pick, Accurate/Fast, Scan now, item boxes with ids, per-material present/used counts.
- [ ] Project → Materials: **Camera** card (camera vs ledger per material, last snapshot, zones) + **Suggestions** list (Confirm opens prefilled consumption form / Dismiss); material form gets *Camera label* + *Units per item*.
- [ ] Settings → CV devices: cameras show their role.

### 6. Tests
- [ ] Station: PPE track rules with a fake detector (confirm, cooldown, too far, required PPE filter, anonymous vs identified); materials diff → used events; state survives restart.
- [ ] Hadi's `test_logic.py` in CI.
- [ ] API: observation idempotency, label → material mapping (zone overrides label), confirm creates exactly one consumption + balance moves, dismiss, double confirm 409, roles (CT/VW 403), tenancy probes for zones/observations/suggestions.
- [ ] Seed: camera labels on cement/bricks, one zone, one pending suggestion.

### 7. Verify on this laptop
- [ ] Measure: PPE fps, materials accurate/fast seconds per frame, RAM with all three models loaded (laptop has ~14 GB, ~3 GB free while dev stack runs).
- [ ] Walk-through: helmet off for 5 s → violation with your name on the Safety tab + bell; place a cement bag in a zone → present, remove it → suggestion → confirm → ledger balance drops.

## Deliverables

Three station pages each work with the laptop camera; real PPE violations (identified when the face is visible) on the Safety tab; materials suggestions confirmed into the ledger; one repo that Ayaan, Hadi and Saad all push to.

## Stretch

RTSP/IP camera source in the station (per camera role + project) · materials "Fast" auto-switch when idle · per-zone snapshot history.

## Risks / notes

- **Licence:** Hadi's weights + `ultralytics` are AGPL-3.0 — fine for the FYP, recheck before any commercial use (as with `buffalo_l`, non-commercial).
- **Privacy:** Hadi's public repo contains the project proposal PDF (personal data) — ask him to remove it / make the repo private. Not copied here.
- **Accuracy limits (Hadi's README):** hi-vis jackets often missed as vest → false "no vest"; head cut off by frame edge → "no helmet"; look-alike items can swap ids; scores from small web-photo sets, not site footage.
- **RAM:** torch + CLIP + OWLv2 + insightface together may not fit next to the dev stack; one page at a time + lazy loading, unload materials models when idle if needed.
