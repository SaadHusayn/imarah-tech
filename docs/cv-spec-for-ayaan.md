# CV Service Specification — Attendance & Safety Gear

| | |
|---|---|
| **Project** | Imarah.Tech — Module 2 (Construction Site Management) |
| **Audience** | Ayaan Moeen (CV service owner) |
| **Author** | Saad Hussain (Module 2 backend / frontend) |
| **Version** | v1.1 |
| **Status** | Implemented on the backend; attendance side running via the CV station (see `cv-station.md`) |
| **Related** | `cv-integration.md` (design rationale), `decisions/decision-log.md` (D-016 … D-019) |

> **How to use this doc:** Sections 1–5 explain *what* and *why*. Section 6 is the **API contract** — the part that must match exactly between your service and the backend. Anything marked **MUST** is required for integration; **SHOULD** is strongly recommended; **MAY** is optional. If you need to change the contract, edit this file and tell Saad before coding against the change.

---

## 1. Purpose & Scope

Build a **CV service** that:

1. **Attendance** — recognizes workers who stand in front of a camera at the site's *attendance point* and reports "worker X seen at time T".
2. **Safety gear** — watches the work area in real time, detects people **not wearing required PPE**, tries to identify them by face, and reports a violation (identified or anonymous) with a snapshot.

### In scope (Ayaan)

- Reading camera streams, frame sampling.
- Person detection, PPE detection, tracking.
- Face detection, face embedding, face matching, liveness check.
- Building and maintaining the face gallery (from worker photos pulled from the backend).
- Sending events to the backend, with retry/offline buffering.
- On-screen feedback on the site laptop screen at the attendance point (see §4.2).

### Out of scope (Saad's backend handles)

- Deciding attendance **status** (present / absent / half day), check-in / check-out, overtime.
- Storing violations, dashboards, manager review, reports.
- Worker records, projects, PPE requirements configuration, users, auth.

**Golden rule:** the CV service reports **what it saw**. The backend decides **what it means**.

---

## 2. Glossary

| Term | Meaning |
|---|---|
| **Attendance point** | Designated spot at the site (tripod, site office) where workers face the camera on arrival and departure. |
| **Station camera** | Camera at the attendance point. Role = `attendance`. **Default: the site laptop's built-in webcam** (laptop sits at the attendance point; screen gives feedback). External USB/IP camera optional. |
| **Site camera** | Camera overlooking the work area. Role = `safety`. |
| **Gallery** | Set of face embeddings for workers assigned to a project. Lives only in the CV service. |
| **Embedding** | Numeric vector representing a face (model-specific). |
| **Attendance event** | "Worker X recognized at the station at time T." |
| **Safety event** | "Person (worker X or unknown) missing required PPE, confirmed over time, at time T." |
| **Track** | One person followed across frames by the tracker (stable `track_id` within one camera). |
| **CV device** | One running instance of the CV service (one site laptop). Has its own API key. |
| **Edge** | The CV service runs on a laptop/PC at the site, not in the cloud. |

---

## 3. System Context

```
            SITE (LAN)                                         CLOUD / LOCAL BACKEND
┌──────────────────────────────────────────┐          ┌─────────────────────────────────┐
│ [Station camera]  (laptop webcam)        │          │  Module 2 Backend (Saad)        │
│        │ USB (built-in)                  │          │  /api/v1/integrations/cv/*      │
│        ▼                                 │  HTTPS   │                                 │
│ ┌──────────────────────────────────┐     │ ───────► │  - stores events                │
│ │  CV Service (Ayaan) — Python     │     │  JSON +  │  - computes attendance          │
│ │  - attendance pipeline           │     │  JPEG    │  - stores violations            │
│ │  - safety pipeline               │     │ ◄─────── │  - serves worker list + photos  │
│ │  - gallery (embeddings)          │     │  worker  │                                 │
│ │  - outbox queue (SQLite)         │     │  list,   │  PostgreSQL + object storage    │
│ └──────────────────────────────────┘     │  config  └─────────────────────────────────┘
│        ▲ RTSP / MJPEG                    │
│ [Site camera(s)] (phone / IP camera)     │
└──────────────────────────────────────────┘
```

- **Phase 1 (now):** everything runs **locally** on dev machines. Backend at `http://localhost:8000`.
- **Phase 2:** backend hosted in cloud; CV service stays on a laptop at the site (edge).
- **Default hardware:** 1 laptop at the attendance point (built-in webcam = station camera, screen = worker feedback) + 1 phone running an IP camera app (e.g. IP Webcam / DroidCam) pointed at the work area = site camera, on the same Wi-Fi. Source type `int` = local webcam index, `string` = stream URL; support both.

---

## 4. Pipelines

### 4.1 Gallery sync (enrollment)

1. On startup and then **every 5 minutes**, call `GET /projects/{project_id}/workers?updated_since=<last_sync>` (§6.4).
2. For each worker returned:
   - `status = active` **and** `biometric_consent = true` **and** `photo_url != null` → download photo (§6.5), compute embedding, upsert in gallery.
   - Otherwise (inactive, removed from project, consent withdrawn, photo removed) → **delete** from gallery.
3. If `photo_updated_at` changed → recompute embedding.
4. If a photo has **no detectable face / multiple faces** → skip that worker and report it in the heartbeat (`enrollment_failures`, §6.3) so the manager can retake the photo.
5. Store `last_sync` = response `server_time`.
6. Gallery **MUST** be scoped per project. Match faces only against workers of the camera's project.

> Embeddings never leave the CV service. The backend stores only the original photo.

### 4.2 Attendance pipeline (station camera)

```
frame (2–5 fps) → face detection → largest face only → liveness check
   → embedding → match against project gallery
   → match ≥ threshold → throttle → queue attendance event → feedback on laptop screen
   → no match         → laptop screen shows "Not recognized, please contact supervisor" (no event sent)
```

Requirements:

| # | Requirement | Level |
|---|---|---|
| A1 | Process only the **largest / most central face** per frame (one person at a time at the station). | MUST |
| A2 | Send event only if match score ≥ `match_threshold` (your calibration; normalize score to 0–1 as `id_confidence`). | MUST |
| A3 | **Throttle:** max **1 attendance event per worker per 60 s** (a worker standing 10 s = 1 event, not 50). | MUST |
| A4 | Liveness check (blink / head movement / anti-spoof model) to block photo-of-photo. Report result in `liveness`. | SHOULD |
| A5 | Feedback on the **laptop screen** (no separate kiosk hardware): "✓ Ali Khan — 08:02" or "Not recognized". Laptop placed at the attendance point, screen visible to the worker. | SHOULD |
| A6 | Unknown faces are **not** sent as attendance events. | MUST |
| A7 | **Do not** compute check-in, check-out, or status — backend does it from the stream of events (first event of day = in, last = out). | MUST |

### 4.3 Safety pipeline (site camera)

```
frame (1–2 fps) → person detection + PPE detection → tracker (ByteTrack / BoT-SORT)
   → per track: required PPE missing?
        → missing continuously ≥ confirm_seconds (5 s) → CONFIRMED violation
        → cooldown check (same track + same type, 10 min) → skip if in cooldown
   → identification attempt:
        best frame of track (largest, most frontal face)
        face ≥ 40 px and match ≥ threshold → worker_id
        else                               → worker_id = null (anonymous)
   → snapshot (annotated) → queue safety event
```

Requirements:

| # | Requirement | Level |
|---|---|---|
| S1 | Sample **1–2 fps** per site camera. | SHOULD |
| S2 | Use a tracker; every violation tied to a `track_id`. | MUST |
| S3 | **Temporal confirmation:** raise only if required item missing for ≥ `confirm_seconds` (default 5) on same track. | MUST |
| S4 | **Cooldown:** max 1 event per (track, violation_type) per `cooldown_minutes` (default 10). If a track is lost and re-acquired, a new track id is acceptable (backend tolerates some duplicates). | MUST |
| S5 | Only raise violations for PPE items in the project's `required_ppe` (from config, §6.2). | MUST |
| S6 | One event MAY contain multiple violation types (e.g. `["no_helmet", "no_vest"]`) for the same person. | MAY |
| S7 | Identification via the **same face model + gallery** as attendance; use best frame of the track; skip if face < `min_face_px` (default 40). | MUST |
| S8 | If not identified → `worker_id: null`. Anonymous violations are valid and expected. | MUST |
| S9 | Snapshot: full frame JPEG with person bbox drawn, long side ≤ 1280 px, ≤ 1 MB. Optional face crop. | MUST |
| S10 | Safety events **never** create attendance (backend ignores them for attendance). | — (backend) |

### 4.4 PPE classes

| Code | Item | v1 |
|---|---|---|
| `helmet` | Hard hat | **MUST** detect |
| `vest` | Hi-vis vest | **MUST** detect |
| `boots` | Safety boots | MAY |
| `gloves` | Gloves | MAY |
| `mask` | Dust mask | MAY |
| `harness` | Fall harness | MAY |

Violation type = `no_<item>` (e.g. `no_helmet`). Candidate public datasets: Ultralytics *Construction-PPE*, *SH17*, *Hard Hat Workers*, *SHWD* — your choice.

---

## 5. Configuration (CV service side)

Suggested `config.yaml` (local to the CV device). Backend URL + API key come from env vars.

```yaml
backend:
  base_url: ${IMARAH_BACKEND_URL}        # http://localhost:8000/api/v1/integrations/cv
  api_key: ${IMARAH_CV_API_KEY}          # issued by backend, see §6.1
  timeout_seconds: 10

project_id: "8b0e1c1e-2d6f-4d3a-9a51-5f6f7a0b1c2d"

cameras:
  - camera_id: "station-01"
    role: attendance
    source: 0                                   # laptop built-in webcam (OpenCV device index)
    fps: 3
  - camera_id: "site-01"
    role: safety
    source: "rtsp://192.168.1.21:8554/live"
    fps: 2

gallery_sync_interval_seconds: 300
heartbeat_interval_seconds: 60
outbox_db: "./outbox.sqlite"
```

Thresholds (`match_threshold`, `confirm_seconds`, `cooldown_minutes`, `min_face_px`, `required_ppe`) come from the backend config endpoint (§6.2) so the manager can change them without touching the laptop. Local values are fallbacks only.

---

## 6. API Contract (v1)

### 6.0 Conventions

| Item | Rule |
|---|---|
| Base URL | `{BACKEND}/api/v1/integrations/cv` |
| Format | JSON (UTF-8), except safety events (multipart) |
| IDs | UUID v4 strings |
| Timestamps | ISO-8601 **with offset**, e.g. `2026-11-13T08:02:11+05:00` (Asia/Karachi). Use the time the frame was captured, not the time sent. |
| Idempotency | Every event has a client-generated `event_id` (UUID v4). Re-sending the same `event_id` is safe — backend returns `duplicate`, not an error. |
| Versioning | `v1` in path. Breaking changes → `v2`. Additive fields may appear anytime — **ignore unknown fields**. |
| Errors | `{ "error": { "code": "string", "message": "string", "details": {} } }` |

### 6.1 Authentication

- An org admin registers a **CV device** in the web app for a project → backend shows an **API key once** (e.g. `cvk_live_3f9a…`).
- Every request **MUST** send header: `X-API-Key: <key>`
- Key is bound to one organization and one or more projects. Wrong project → `403`.
- Keep the key in env vars / `.env`, never commit it.

### 6.2 `GET /config`

Returns device identity, projects, and per-project settings. Call at startup and every gallery sync.

**Response 200**
```json
{
  "device_id": "c3a1…",
  "device_name": "Gulshan Tower — Laptop 1",
  "server_time": "2026-11-13T08:00:00+05:00",
  "projects": [
    {
      "project_id": "8b0e1c1e-2d6f-4d3a-9a51-5f6f7a0b1c2d",
      "name": "Gulshan Tower",
      "timezone": "Asia/Karachi",
      "required_ppe": ["helmet", "vest"],
      "settings": {
        "match_threshold": 0.80,
        "confirm_seconds": 5,
        "cooldown_minutes": 10,
        "min_face_px": 40,
        "attendance_throttle_seconds": 60,
        "unknown_threshold": 0.25,
        "margin": 0.10,
        "confirm_frames": 3,
        "confirm_window_seconds": 5,
        "repeat_cooldown_seconds": 30
      }
    }
  ]
}
```

### 6.3 `POST /heartbeat`

Every 60 s. Lets the dashboard show "camera online / offline".

**Request**
```json
{
  "sent_at": "2026-11-13T08:01:00+05:00",
  "service_version": "0.3.1",
  "cameras": [
    { "camera_id": "station-01", "role": "attendance", "status": "online", "fps": 3.0 },
    { "camera_id": "site-01", "role": "safety", "status": "offline", "fps": 0, "error": "stream timeout" }
  ],
  "gallery": { "project_id": "8b0e…", "enrolled": 42, "last_sync": "2026-11-13T07:55:00+05:00" },
  "enrollment_failures": [
    { "worker_id": "a1b2…", "reason": "no_face_detected" }
  ],
  "outbox_pending": 0
}
```
`enrollment_failures[].reason` ∈ `no_face_detected`, `multiple_faces`, `photo_download_failed`, `low_quality`.

**Response 204** (no body).

### 6.4 `GET /projects/{project_id}/workers?updated_since=<ISO-8601>`

Workers relevant to the gallery. Without `updated_since` → full list. With it → only workers changed since then (including ones that must now be removed).

**Response 200**
```json
{
  "server_time": "2026-11-13T08:00:00+05:00",
  "workers": [
    {
      "worker_id": "a1b2c3d4-…",
      "full_name": "Ali Khan",
      "trade": "mason",
      "contractor_name": "Rashid Builders",
      "status": "active",
      "assigned_to_project": true,
      "biometric_consent": true,
      "photo_url": "/api/v1/integrations/cv/workers/a1b2c3d4-…/photo",
      "photo_updated_at": "2026-11-10T12:30:00+05:00"
    },
    {
      "worker_id": "e5f6…",
      "full_name": "Bilal Ahmed",
      "status": "inactive",
      "assigned_to_project": false,
      "biometric_consent": true,
      "photo_url": null,
      "photo_updated_at": null
    }
  ]
}
```

**Enroll rule:** `status == "active" && assigned_to_project && biometric_consent && photo_url != null`. Anything else → remove from gallery.

### 6.5 `GET /workers/{worker_id}/photo`

Returns image bytes (`image/jpeg` or `image/png`). Requires `X-API-Key`. `404` if no photo.

### 6.6 `POST /attendance-events`

Batch of 1–100 events. Send as soon as available; batch when catching up from the outbox.

**Request**
```json
{
  "events": [
    {
      "event_id": "0f8fad5b-d9cb-469f-a165-70867728950e",
      "project_id": "8b0e1c1e-2d6f-4d3a-9a51-5f6f7a0b1c2d",
      "camera_id": "station-01",
      "worker_id": "a1b2c3d4-…",
      "id_confidence": 0.93,
      "liveness": "passed",
      "seen_at": "2026-11-13T08:02:11+05:00"
    }
  ]
}
```
| Field | Type | Req | Notes |
|---|---|---|---|
| `event_id` | uuid | ✔ | Idempotency key |
| `project_id` | uuid | ✔ | |
| `camera_id` | string | ✔ | From config |
| `worker_id` | uuid | ✔ | Never null for attendance |
| `id_confidence` | float 0–1 | ✔ | |
| `liveness` | enum | ✔ | `passed` \| `failed` \| `not_checked` |
| `seen_at` | datetime | ✔ | Frame capture time |
| `direction` | enum \| null | ✖ | **v1.1.** `entry` \| `exit` when the station has an Entry/Exit toggle (Ayaan's sessions). `null` = old rule (first sighting of the day = check-in, last = check-out). |

**Response 200** — per-event result:
```json
{
  "results": [
    { "event_id": "0f8fad5b-…", "status": "accepted" },
    { "event_id": "7c9e6679-…", "status": "duplicate" },
    { "event_id": "550e8400-…", "status": "rejected", "reason": "worker_not_assigned" }
  ]
}
```
`status` ∈ `accepted` | `duplicate` | `rejected`. `reason` ∈ `worker_not_found`, `worker_not_assigned`, `project_not_allowed`, `invalid_timestamp`, `validation_error`.
`accepted` and `duplicate` → remove from outbox. `rejected` → remove from outbox and **log locally** (do not retry).

### 6.7 `POST /safety-events`

**One event per request**, `multipart/form-data` (because of the image).

| Part | Content-Type | Req | Notes |
|---|---|---|---|
| `event` | `application/json` | ✔ | Metadata (below) |
| `snapshot` | `image/jpeg` | ✔ | Annotated full frame, ≤ 1 MB, long side ≤ 1280 px |
| `face_crop` | `image/jpeg` | ✖ | Best face crop if available |

**`event` part**
```json
{
  "event_id": "9b2f6c1a-…",
  "project_id": "8b0e1c1e-2d6f-4d3a-9a51-5f6f7a0b1c2d",
  "camera_id": "site-01",
  "track_id": "site-01:1734",
  "detected_at": "2026-11-13T10:42:05+05:00",
  "violation_duration_seconds": 7.5,
  "violations": ["no_helmet"],
  "ppe": {
    "helmet": { "present": false, "confidence": 0.94 },
    "vest":   { "present": true,  "confidence": 0.88 }
  },
  "person_bbox": { "x": 412, "y": 160, "w": 118, "h": 290, "frame_w": 1280, "frame_h": 720 },
  "worker_id": "a1b2c3d4-…",
  "id_confidence": 0.84,
  "face_px": 62
}
```
| Field | Type | Req | Notes |
|---|---|---|---|
| `event_id` | uuid | ✔ | Idempotency key |
| `project_id`, `camera_id` | | ✔ | |
| `track_id` | string | ✔ | `<camera_id>:<tracker id>` |
| `detected_at` | datetime | ✔ | When violation was **confirmed** |
| `violation_duration_seconds` | float | ✔ | How long missing before confirm |
| `violations` | string[] | ✔ | ≥1 of `no_helmet`, `no_vest`, `no_boots`, `no_gloves`, `no_mask`, `no_harness` |
| `ppe` | object | ✔ | Per detected item: `present`, `confidence` |
| `person_bbox` | object | ✔ | Pixel coords in the snapshot |
| `worker_id` | uuid \| null | ✔ | `null` = anonymous |
| `id_confidence` | float \| null | ✔ | `null` if no ID attempt / no face |
| `face_px` | int \| null | ✖ | Face height in px used for ID |

**Response 201**
```json
{ "event_id": "9b2f6c1a-…", "status": "accepted", "violation_id": "f47ac10b-…" }
```
Same `event_id` again → `200` with `"status": "duplicate"`.

### 6.8 HTTP status codes & retry policy

| Code | Meaning | CV action |
|---|---|---|
| 200 / 201 / 204 | OK | Remove from outbox |
| 400 / 422 | Bad payload | Log, drop, **fix the bug** — don't retry |
| 401 | Bad / missing API key | Stop sending, show alert on laptop screen + log |
| 403 | Project not allowed for this key | Log, drop |
| 404 | Worker / project not found | Log, drop; trigger gallery re-sync |
| 413 | Image too large | Re-compress once, retry; else drop |
| 429 | Rate limited | Retry after `Retry-After` header |
| 5xx / network error / timeout | Backend down / no internet | **Keep in outbox**, retry with exponential backoff (2 s → 4 s → … max 5 min) |

### 6.9 Offline buffering (outbox)

Site internet is unreliable. The CV service **MUST**:
- Write every event (and snapshot file path) to a local **outbox** (SQLite) *before* sending.
- Delete from outbox only after `accepted` / `duplicate` / non-retryable rejection.
- Keep original timestamps (`seen_at`, `detected_at`) — backend handles late events correctly.
- Retain unsent events up to **7 days**.

---

## 7. Performance targets (v1, demo laptop, CPU-only acceptable)

| Metric | Target |
|---|---|
| Station: face → feedback on laptop screen | ≤ 2 s |
| Station: event reaches backend (online) | ≤ 5 s |
| Safety: violation confirmed → backend (online) | ≤ 10 s after confirmation |
| Throughput | 1 station camera @ 3 fps + 1 site camera @ 2 fps on one laptop |
| Gallery size | ≥ 100 workers per project |
| Memory | Fits on 8 GB RAM laptop |

---

## 8. Evaluation metrics (for FYP report)

| Area | Metric |
|---|---|
| PPE detection | mAP@0.5 per class (helmet, vest), precision, recall on a held-out test set |
| Face ID — station | Rank-1 accuracy, TAR @ FAR=1%, false-accept rate on unknown faces |
| Face ID — site | **Identification rate** of confirmed violations (% with `worker_id`), precision of those IDs |
| Liveness | Spoof rejection rate (photo / screen attacks) |
| System | False violations per hour (manual review), end-to-end latency, FPS |

---

## 9. Testing & integration plan

| Step | Owner | What |
|---|---|---|
| 1 | Saad | Provide **mock backend** (`mock_backend.py`, FastAPI) implementing §6 with fixed responses + logging received events. |
| 2 | Saad | Provide **sample fixtures**: `fixtures/workers.json`, sample photos, example request bodies. |
| 3 | Ayaan | Develop against mock backend; contract test: every request validated against §6 schemas. |
| 4 | Saad | Real backend endpoints + OpenAPI at `/docs` (auto-generated). Swap base URL. |
| 5 | Both | Local end-to-end test: laptop (webcam = station) + 1 phone (IP Webcam app = site camera) + local backend. Scenarios below. |
| 6 | Both | Hosted test: backend in cloud, CV on laptop. |

**End-to-end scenarios**
1. Enrolled worker at station → attendance event → appears on daily sheet as `cv`.
2. Same worker stands 20 s → exactly 1 event (throttle).
3. Unknown person at station → no event, laptop screen shows "Not recognized".
4. Photo of a worker held to station → liveness `failed` (backend flags it).
5. Worker without helmet in site view ≥ 5 s → 1 identified violation with snapshot.
6. Same, face hidden / far away → anonymous violation.
7. Person removes helmet for 2 s → **no** violation.
8. Internet off 10 min → events buffered → internet on → all delivered, no duplicates.
9. New worker added in app → enrolled within 5 min.
10. Worker set inactive → removed from gallery within 5 min.

---

## 10. Open questions for Ayaan

1. Face model choice (InsightFace / ArcFace / other)? Your `match_threshold` calibration → we set backend default.
2. PPE model + dataset? Which classes beyond helmet + vest are realistic for v1?
3. Liveness approach — feasible for v1, or `not_checked` for v1?
4. Laptop screen feedback: OpenCV window or small local web page (browser full-screen)?
5. Minimum photo requirements for enrollment (resolution, frontal, count)? We'll show these in the "add worker" form.
6. Any field missing from §6 you need?

---

## 11. Change log

| Version | Change |
|---|---|
| v1.0-draft | Initial spec (Saad) |
| v1.1 | Aligned with Ayaan's `face-attendance` code (commit `3e575af`). Additive only: `direction` on attendance events; recognition settings in `/config` on the model's cosine scale (`match_threshold` 0.45, `unknown_threshold`, `margin`, `confirm_frames`, `confirm_window_seconds`, `repeat_cooldown_seconds`). Station sends an event only when Ayaan's logic confirms a check-in/check-out (N matching frames), not every sighting. Multi-face frames are rejected (his D20) instead of "largest face" (A1). Station HTTP service built around his library — see `cv-station.md`. |
| v1.2 | Phase 8, additive (Hadi's models): camera role `materials`; `/config` lists each project's catalogue `materials` (camera label, units per item); `GET/PUT /projects/{id}/material-zones?camera_id=`; `POST /material-observations` (multipart `event` + optional `snapshot`). Safety events unchanged — now sent by the real PPE pipeline. Details: `cv-site-monitoring.md`. |
