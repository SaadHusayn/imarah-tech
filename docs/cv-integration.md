# CV Integration (Attendance + Safety Gear) — Draft Proposal

Status: **DRAFT** — to discuss with Hadi at team meeting 2026-11-11. CV owner: **Ayaan** (corrected 2026-11-13; earlier text says Hadi). Model internals are the CV owner's; this doc covers how CV output plugs into Module 2.

## 1. Key point: detection ≠ identification

- **Human detection** (YOLO etc.) answers "a person is here" → good for headcount only.
- Attendance needs **"WHO is here"** → requires **identification**:
  - **Face recognition** (rec) — e.g. InsightFace/ArcFace embeddings; enrollment from worker photos captured at registration.
  - Alternatives: QR/ID badge scanned by camera; helmet/vest number OCR. Simpler but forgeable.
- Pipeline: detect person → detect/crop face → embed → match to enrolled worker → emit sighting.

## 2. Camera placement — sites with and without gates

Many sites (esp. open land) have no gate. Whole-site CCTV on poles = expensive, needs power/internet, faces small/helmeted/side-on → poor accuracy. So we use **capture modes**, configurable per project. All modes produce the **same sighting events** → same backend rules.

| Mode | Where | How | Best for |
|---|---|---|---|
| **A. Mobile attendance station** (rec default) | Phone/tablet on tripod or held by manager at a **designated attendance point** (site office, container, tent, water point) | PWA camera; workers face camera ~2 s at arrival + departure ("face punch") | Open-land sites, zero hardware cost |
| **B. Fixed gate camera** | IP/USB camera at gate | Passive; workers walk past | Gated / enclosed sites |
| **C. Photo roll-call** | Manager's phone | Group photo/video pan at fixed times (e.g. 09:00, 13:00, 16:30); CV identifies all faces in frame | Large crews, fallback when station not used |

**Assumption A-1:** every project defines ≥1 *attendance point* (physical or virtual). For open sites, attendance point = mobile station. Documented as project assumption.

Why Mode A default:
- Fits free-tier constraint — no hardware purchase.
- Reuses PWA camera-capture component built for Module 1.
- Demoable in viva with laptop webcam.
- Controlled pose + distance → highest face-recognition accuracy.

Anti-cheat for mobile modes:
- Device sends **GPS** with each batch → backend rejects if outside project geofence (project lat/lng + radius).
- **Liveness check** (blink/head-turn or anti-spoof model) to block photo-of-photo — Hadi to assess.
- Station device registered to project (device ID + API key), not any random phone.

Inference location: phone only captures frames → uploads to CV service (server-side model). On-device models too heavy for low-end phones.

## 3. Split of responsibility (rec)

| CV service (Hadi) | Module 2 backend (Saad) |
|---|---|
| Video/frames → identify worker | Receive sightings, store raw |
| Emit **sightings** only: who, where, when, confidence | Apply **attendance rules** (status, in/out, OT) |
| Enrollment: build embeddings from worker photos | Store worker photos; trigger enrollment |
| No knowledge of payroll/shift rules | Rules configurable per org |

Reason: separation of concerns. CV stays a pure "recognizer"; business rules live in one place, changeable without retraining/redeploying CV.

## 4. Sighting event contract (draft)

`POST /api/v1/integrations/cv/sightings` (API-key auth, batch) — **superseded by unified `observations` event, see §11**

```json
{
  "camera_id": "gate-01",
  "capture_mode": "mobile_station | fixed_camera | photo_rollcall",
  "project_id": "uuid",
  "device_location": { "lat": 24.91, "lng": 67.08 },
  "sightings": [
    {
      "worker_id": "uuid | null",
      "confidence": 0.93,
      "seen_at": "2026-11-10T08:02:11+05:00",
      "snapshot_url": "optional"
    }
  ]
}
```

- `worker_id = null` → unknown face → review queue.
- `confidence < threshold` (e.g. 0.80, org setting) → flagged for manager review, not auto-applied.
- CV sends in batches every N seconds/minutes; de-dupes same worker within short window.

## 5. Attendance rules (backend)

Per worker, per project, per day:

1. **check_in** = first accepted sighting of day.
2. **check_out** = last accepted sighting of day (updated on each new sighting).
3. **hours** = check_out − check_in − break (org setting, default 1 h lunch).
4. **Status** computed at end-of-day job (e.g. 23:59) — thresholds are org settings:

| Condition | Status |
|---|---|
| hours ≥ full-day threshold (default 7 h) | `present` |
| half-day threshold (default 3.5 h) ≤ hours < full | `half_day` |
| assigned worker, **no sightings** | `absent` |
| only 1 sighting (in = out) | `present?` → **flag for review** (missed exit) |
| photo_rollcall mode: seen in all roll-calls / ≥ half / none | `present` / `half_day` / `absent` (in/out = first/last roll-call seen) |
| approved leave exists | `leave` (manual only — CV can't know) |

5. **overtime_hours** = time beyond shift end (default 17:00), rounded to 0.5 h.
6. All CV-derived records: `source = cv`. Manager can override any → `source = manual`, original kept in audit log.

## 6. Daily sheet behaviour with CV

- Records pre-filled from CV with "CV" badge + confidence.
- Flagged rows (low confidence, single sighting, unknown faces) highlighted at top.
- Manager reviews → Save. Same screen as manual mode.

## 7. Questions for Hadi (meeting 2026-11-11)

0. Agree capture modes A/B/C + Mode A as default for FYP demo?
1. Identification method: face recognition? badge? other?
2. Photos needed per worker for enrollment (count, angle)? Who triggers enrollment?
3. Input: live RTSP stream / webcam / uploaded video / phone camera?
4. Where CV runs (laptop for demo? cloud GPU free tier?) — affects deployment.
5. Push sightings to our API (rec) vs we poll?
6. Expected accuracy/confidence range → threshold defaults.
7. Timeline — when first working version? Until then we build + test with a **mock CV script** that posts fake sightings.

## 8. Privacy note

Face data = biometric personal data. Store embeddings in CV service only, not raw face crops long-term; record worker consent flag at registration.

---

# Part 2 — Safety Gear (PPE) Detection

## 9. Two levels of safety detection

| Level | Answers | Difficulty | Value |
|---|---|---|---|
| **L1 — Anonymous compliance** | "A person without helmet at 10:42, zone X" + snapshot | Easy: person + PPE detector (YOLO) | Site compliance %, trends, evidence |
| **L2 — Identified violation** | "**Ali Khan** without helmet at 10:42" | Hard: needs PPE detector **+ identification** | Accountability per worker / contractor |

L2 is harder because on-site footage = distance, side angles, dust, face cloths (common in Karachi heat/dust) → face recognition weak.

## 10. Recommended approach — hybrid, reusing attendance pipeline

**Checkpoint PPE check (identified, high accuracy)**
- At attendance station / gate, same frame runs **two models**: face-ID + PPE detector.
- Worker punches in without helmet → violation with `worker_id` known (face clear, close range).
- Station can show live alert: "Helmet missing" → worker corrects before entering.
- Catches "arrived without gear". Cheap — no extra camera.

**On-site spot checks (identity best-effort)**
- Sources: photo roll-call (Mode C), fixed site cameras if any, manager's phone patrol photos.
- PPE detector finds non-compliant person → tries face-ID on that crop:
  - confident match → identified violation
  - no match → **anonymous violation** with snapshot; manager can tag worker manually from list (or leave anonymous).
- Catches "removed helmet after entry" — real risk entry check misses.

**Not doing (out of FYP scope):** cross-camera person tracking / re-identification by clothing.

## 11. Effect on attendance system

1. **One CV pipeline, one event type.** CV sends **observations**, not separate attendance/safety events:

```json
{
  "worker_id": "uuid | null",
  "id_confidence": 0.93,
  "seen_at": "2026-11-10T08:02:11+05:00",
  "ppe": { "helmet": true, "vest": false },
  "ppe_confidence": { "helmet": 0.97, "vest": 0.88 },
  "snapshot_url": "..."
}
```

   Backend splits it: identified observation → attendance sighting; PPE missing (for gear required on that project) → safety violation. Endpoint renamed: `POST /api/v1/integrations/cv/observations`.

2. **Shared identity layer** — same worker enrollment/embeddings serve both. Enrollment quality matters twice.

3. **Roll-call photos (Mode C) do double duty** — attendance + safety spot check.

4. **Missing PPE does NOT block or alter attendance.** Attendance records presence (fact); violation is separate record. No automatic pay deduction (legal/ethical risk; org can handle manually). Keeps modules decoupled.

5. **Anonymous observations** (`worker_id = null`) feed safety stats but never attendance.

## 12. Data model impact (Module 2)

- `project_ppe_requirements` — which gear required per project (helmet, vest, boots, gloves, harness…).
- `safety_violations` — id, org, project, worker_id (nullable), contractor_id (derived, nullable), type (`no_helmet`, `no_vest`, …), detected_at, source (`cv`/`manual`), confidence, snapshot_url, status (`open`/`acknowledged`/`resolved`/`dismissed`), reviewed_by, notes.
- `safety_incidents` — manual log of accidents/injuries (separate from PPE violations).
- Dashboard: compliance % per project/day, violations per contractor, repeat offenders, open violations.
- Manual entry possible now (site manager logs violation) → CV fills same table later.

## 13. Extra questions for Hadi

8. PPE classes the model will detect (helmet, vest, others?) — dataset availability.
9. Can face-ID + PPE run on same frame in one service call?
10. Accuracy of face-ID on on-site (non-checkpoint) photos — decide if L2 on-site realistic or anonymous only.

---

# Part 3 — Revised Plan (2026-11-13, proposed by Saad, pending lock)

- **Attendance:** Mode A only — camera at designated attendance point.
- **Safety:** real-time IP/mobile camera(s) covering the work area → PPE detection → crop violator → face-ID (attendance model) → identified or anonymous violation. Check-in-only PPE check rejected: doesn't cover actual work time.

## Feasibility assessment

Verdict: **feasible**, with these engineering conditions:

1. **Frame sampling** — process 1–2 fps, not 30. Safety doesn't need video rate. YOLOv8n/v11n runs this on laptop CPU.
2. **Tracking** — per-camera tracker (ByteTrack/BoT-SORT, built into Ultralytics). Without it, one person without helmet = a violation every frame.
3. **Temporal confirmation** — raise violation only if missing gear persists ≥ N seconds (e.g. 5 s) on same track → cuts false positives (helmet occluded, head turned).
4. **Cooldown / de-dup** — max 1 violation per track per type per M minutes (e.g. 10).
5. **Best-frame selection** — for ID, pick frame in the track with largest, most frontal face; skip ID if face < ~40 px → anonymous.
6. **Gallery narrowing** — match face only against workers assigned to that project (tens, not thousands) → much higher accuracy.
7. **Expected ID rate on site is low-moderate** (distance, angle, face cloths). Anonymous fallback makes this acceptable; report ID rate as evaluation metric.
8. **Compute location — edge, not cloud.** Real-time inference needs always-on machine; free cloud tiers sleep / lack CPU and streaming video to cloud costs bandwidth. CV service runs on a **site laptop/PC**, reads camera streams on LAN (phone via IP Webcam/DroidCam app or IP camera RTSP), sends only **events + snapshots** to cloud backend.
9. **Coverage assumption** — camera covers main open work zone; enclosed floors/basements not covered (documented limitation).
10. **Manager review** — every violation reviewable/dismissable → false positives don't pollute stats.
