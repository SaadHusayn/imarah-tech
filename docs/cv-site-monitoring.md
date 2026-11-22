# Site monitoring — how Hadi's safety-gear and materials models run in Module 2

**Status:** working on the dev laptop (Phase 8, 2026-11-20). **Code:** model package `ml/site-monitoring/src/site_monitoring/`
(Hadi, from `FYP-I` @ `8d6a5db`) · station glue `services/cv-station/station/{safety,materials,site_models,tracker,uploads}.py` ·
backend `apps/api/app/modules/integrations_cv/materials_cam.py`, `apps/api/app/modules/materials/camera.py` · pages
`apps/web/src/features/cv/{safety,materials}-station.tsx`, Project → Materials → *Materials camera* card.
Decisions D-060 … D-067.

## 1. Pages and runtime (D-061)

```
 laptop webcam ─► /station/attendance ─┐                       ┌─ Ayaan: face attendance (+ face ID for safety)
                  /station/safety ─────┼─ frames ─► station ───┼─ Hadi: PPE YOLOv8s           ──► backend
                  /station/materials ──┘    :8200 (one key)    └─ Hadi: YOLO11s + OWLv2 + CLIP     (X-API-Key)
```

- One local station service, one device key; each page uses the laptop camera, one at a time.
- Models load on first use of their page (`/safety/start`, `/materials/start`); attendance-only never imports torch.
- Each role has its own camera id: `<CAMERA_ID>`, `<CAMERA_ID>-safety`, `<CAMERA_ID>-materials`. The heartbeat
  reports a role's camera once its page has been opened (Settings → CV devices shows them).
- Later: a fixed site camera per role + project; the station would read RTSP instead of browser frames — same pipeline.

## 2. Safety gear (`/station/safety`, D-065)

Per frame (~2 fps): Hadi's `PpeModel.analyze` → people with helmet/vest yes/no (his rule: a violation is *a person with
no helmet/vest box on them*, not the model's weak "no helmet" class) → IoU tracker (track id per person, dropped after
4 s unseen) → per track and item a *missing since* timer.

| Rule (cv-spec §4.3) | How |
|---|---|
| S3 confirm | item missing ≥ `confirm_seconds` (5) without a break; any frame with the item resets the timer |
| S4 cooldown | one event per track + item per `cooldown_minutes` (10); a new track after the person leaves the frame for > 4 s may report again (spec allows) |
| S5 required PPE | project's required PPE ∩ {helmet, vest} — boots/gloves/mask/harness can't be seen by this model |
| too far | people shorter than ~60 px at 640 px input are shown grey and never judged (Hadi's `too_far`) |
| S7 identification | while an item is missing, Ayaan's engine looks for a face in the person crop (up to 10 tries per track); face ≥ `min_face_px` and *matched* → `worker_id`, else anonymous |
| S9 snapshot | full frame, offender boxed red with "NO HELMET – name", long side ≤ 1280 px, ≤ 1 MB |
| ppe confidence | the model gives no per-item score; the person detection's confidence is sent for each item |

Events go through a SQLite upload queue (`uploads.db`, retries with backoff, 7 days) to the unchanged
`POST /safety-events`, so violations, snapshots, contractor tagging and notifications work exactly as in Phase 5.
`make dummy-ppe` still exists for demos without a person.

## 3. Materials (`/station/materials`, D-062 … D-064, D-066)

- **Zones** are drawn on the live picture (Edit zones → drag), each optionally tied to a catalogue material; saved
  in the backend per project + camera (`cv_material_zones`), so they survive restarts and can move to a fixed camera.
- **What the model looks for:** the camera labels set on catalogue materials (Materials → *Camera label*, e.g.
  `cement bags`) + the names of materials tied to zones; nothing set → Hadi's defaults.
- **Accurate / Fast** (D-064): accurate = trained YOLO11s + OWLv2 + CLIP; fast = YOLO11s + CLIP. Accurate frames need 2
  agreeing scans before a state change, fast 3. Auto-scan, or "Scan now".
- **What the page draws:** numbered items (green present / red used), and every raw detection of the latest scan that
  is not a numbered item yet — amber dashed *confirming* inside a zone, grey dashed *outside zones, not counted*. Without
  the raw boxes nothing was visible until an item had been confirmed (2 accurate scans) or when it sat outside every zone.
- **Tracking state** (item ids, zone history) is kept in `data/materials.db`, so a restart keeps counting (D-066).
  "Start a fresh count" forgets it.
- **Used → suggestion** (D-062): an item that was present and is now *used* (taken out of the zone or gone) is reported
  once, grouped by label and the zone it was last in. A zone whose state goes present → used is reported only if it never
  held separate items (piles: sand, gravel) — otherwise the items already covered it. The backend maps each entry to a
  catalogue material (zone's material wins, else matching camera label; several → the one with stock on this project) and
  creates a **suggested consumption** = items × *units per item* (zone entries: quantity left to the site manager), plus a
  bell notification to OA + project SMs. Unlinked labels are stored on the observation only.
- **Confirm** opens a prefilled form (quantity, date, note) → a normal `consumed` transaction through the materials service
  (negative-stock guard, date rules, audit fields) and the suggestion is marked confirmed; or **Dismiss**. OA/SM only.
- **Reports:** an observation is sent when something was used, counts/zone states changed, or every 5 min; a snapshot is
  attached when something was used or at most every 15 min. Project → Materials shows the latest camera count next to the
  ledger balance (the ledger also holds stock out of view, so they are not expected to match).

## 4. Contract v1.2 (additive, `cv-spec-for-ayaan.md` change log)

| Endpoint (device key) | Body / result |
|---|---|
| `GET /config` | each project now has `materials: [{material_id, name, unit, cv_label, units_per_item}]` |
| `GET /projects/{pid}/material-zones?camera_id=` | `[{zone_key, name, box[x1,y1,x2,y2] 0–1, material_id, material_name, status, sees, status_at}]` |
| `PUT /projects/{pid}/material-zones?camera_id=` | `{zones: [...]}` (≤ 20) replaces the camera's zones; a kept key keeps its state unless its material changed |
| `POST /material-observations` | multipart `event` = `{event_id, project_id, camera_id, observed_at, mode, counts[{label, present, used}], zones[{zone_key, sees, status, label}], used[{kind items/zone, label, count, zone_key, item_ids}]}` + optional `snapshot` → `{status accepted/duplicate, suggestions}` (idempotent by `event_id`) |
| `POST /heartbeat` | camera `role` may now be `materials` |

Web app (user auth): `GET /projects/{pid}/materials-camera`, `GET /projects/{pid}/material-suggestions?status=`,
`POST …/material-suggestions/{id}/confirm` `{quantity, txn_date, task_id?, note?}`, `POST …/{id}/dismiss`.
Materials get `cv_label` + `cv_units_per_item`. Migration `0007`.

## 5. Measured on this laptop (CPU only, 12 threads, no GPU)

| | Result |
|---|---|
| PPE model load · per frame | 2.0 s · 0.12–0.16 s (Hadi's samples, 1600–2048 px) → the page runs ~2 fps by design |
| PPE + face ID while gear is missing | ~1.2 s a frame for 3 people (face search ≤ once a second per person, ≤ 10 tries) |
| Materials load YOLO + CLIP · OWLv2 (first run incl. download) | 96 s · 193 s; cached in `~/.cache/huggingface` afterwards |
| Materials per frame, accurate · fast | 5.3–6.2 s · 0.3–0.4 s |
| Fast mode on close-up cement bags | finds none (accurate finds them) — use Accurate for a table-top demo |
| Station memory, all three models loaded | ~2.3 GB |

## 6. Known limits (from Hadi's README, still true)

Hi-vis jackets often not seen as a vest → false *no vest*; a head cut off by the frame edge reads *no helmet*; look-alike
items can swap ids; close-up stacks of cement bags may be boxed as bricks (draw a zone and tie it to the material);
all real-world scores come from small web-photo sets, not site footage; thresholds (60 px too-far, 0.7 look-alike) are
untuned. Weights + `ultralytics` are AGPL-3.0.
