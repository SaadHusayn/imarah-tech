# Phase 8 — Site monitoring: safety gear + materials cameras, one repo

**Goal:** Hadi's safety-gear and materials models run behind their own station pages on the laptop camera; safety violations reach the Safety tab for real (no more dummy), materials observations become **suggested consumptions** the site manager confirms. Ayaan's and Hadi's code move into this repo as normal folders — one repo, three contributors.

**Target:** after Phase 7 · **Branch:** `feature/phase-8-site-monitoring` · **Depends on:** Phases 3, 4, 5 · **Status:** ✅ done (2026-11-20)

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
| D-067 | **Details settled in code** — see decision log. | Claude |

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
- [x] Submodule removed (`.gitmodules`, git config, module dir); Ayaan's tree @ `3e575af` → `ml/face-attendance/`; `station/vendor.py` imports from there. His suite runs from the new place (77 passed, 6 skipped).
- [x] Hadi's tree @ `8d6a5db` → `ml/site-monitoring/` **without** the proposal PDF; inference split into the package `src/site_monitoring/` (`ppe.py`, `materials.py`, `logic.py`, `state.py`, `runtime.py`); his `app.py` test page uses it; `test_logic.py` runs in CI and `make test`.
- [x] `.github/CODEOWNERS` (Ayaan, Hadi; Saad's line left for his GitHub name), `CONTRIBUTING.md`, `ml/README.md`; README, `docs/cv-station.md`, station README updated; `make station-setup` no longer touches submodules.
- [x] Hadi's three `.pt` files committed (22 + 19 + 5 MB); OWLv2/CLIP/buffalo_l downloaded, not committed.
- [x] Remote: `github.com/SaadHusayn/imarah-tech` (its old site code replaced; fonts + palette kept). Inviting Ayaan + Hadi → `progress.md`.

### 1. Station — shared
- [x] Model slots (`station/site_models.py`): load in a background thread on first use of a page, `/status` shows idle/loading/ready/error + accurate-mode state; attendance never imports torch.
- [x] Deps: CPU torch 2.15 / torchvision 0.29 from the PyTorch CPU index, `requirements-site.txt` (pinned), ultralytics 8.4.216 with `--no-deps` (keeps the headless OpenCV Ayaan needs) — in `make station-setup`.
- [x] Contract v1.2 (additive): camera role `materials`; heartbeat lists one camera per role once its page has been opened (`<id>`, `<id>-safety`, `<id>-materials`).
- [x] Upload queue (`uploads.db`) for multipart events: stored first, retried with backoff, 4xx → rejected table, 7-day retention.

### 2. Safety station (`/station/safety`)
- [x] `POST /safety/frames`: Hadi's PPE model → IoU tracker (own, 4 s memory — simpler to test than ultralytics' ByteTrack and enough at 2 fps) → per-track timers (confirm 5 s, cooldown 10 min, required PPE ∩ helmet/vest) → face ID on the person crop (Ayaan's engine, ≤ 10 tries, 1 s apart) → annotated snapshot → queue → `/safety-events`.
- [x] Page: live boxes (green ok / amber pending with countdown / red violation / grey too far), tiles, required-PPE hint, list of sent violations.
- [x] `dummy_ppe.py` kept.

### 3. Materials station (`/station/materials`)
- [x] `POST /materials/frames` (accurate/fast): Hadi's analyze with zones from the backend + labels from the catalogue; state in `materials.db`; used items grouped by label + last zone; emptied pile zones; reports on change / used / every 5 min, snapshot with used or every 15 min.
- [x] Zones: drag on the live picture, name, material; `GET/PUT /materials/zones` → backend.
- [x] Page: Accurate/Fast, auto-scan, Scan now, zone editor, item boxes with ids, counts, sent suggestions, "Start a fresh count".

### 4. Backend
- [x] Migration `0007`: `materials.cv_label`, `materials.cv_units_per_item` (> 0, default 1); `cv_material_zones`; `cv_material_observations` (event_id unique); `material_suggestions`; camera role + notification type checks widened.
- [x] Device-key endpoints: material zones GET/PUT, `POST /material-observations` (idempotent; zone material wins, else camera label; several → one with stock here; unlinked labels stored only); `/config` lists materials.
- [x] User endpoints: `GET /projects/{pid}/materials-camera`, `GET …/material-suggestions`, `POST …/{id}/confirm` (→ `create_transaction(commit=False)` + suggestion in one commit; row locked), `POST …/{id}/dismiss`. OA/SM only.
- [x] Notification `material_suggestion` → OA + project SMs (dedupe per suggestion). Zone-emptied notices come as suggestions (no separate type).

### 5. Web app
- [x] `/station` → `/station/attendance`; shared header with tabs Attendance | Safety gear | Materials.
- [x] Safety page, materials page (above).
- [x] Project → Materials: **Materials camera** card (suggestions with snapshot, Confirm dialog prefilled, Dismiss; camera count vs ledger; zone chips; latest snapshot). Catalogue form: *Camera label* (with suggestions) + *Units per camera item*; catalogue table shows the label.
- [x] Settings → CV devices already lists cameras with their role; description updated.

### 6. Tests
- [x] Station (10): tracker ids/expiry; safety confirm 5 s + identification + cooldown + second item; gap resets timer, too-far never judged, anonymous; materials used items + emptied pile reported once, survives a restart, upload flush; endpoints + heartbeat roles.
- [x] Hadi's `test_logic.py` in CI; Ayaan's suite via `make test`.
- [x] API (6 new, `tests/test_materials_camera.py`): camera label normalisation + config; zones replace/validation/foreign material/other project; observation → 2 suggestions (zone + label), unlinked label ignored, duplicate, camera view, notifications, confirm moves ledger, double confirm 409, dismiss; negative-stock guard keeps it pending, roles (SM non-member 404, VW 403); bad window/project; tenant isolation (other org's key 403, user 404).
- [x] Seed: camera labels on cement / bricks / rebar 12 mm, zone *Cement store* on Tower A, one pending suggestion (4 bags) with a DEMO snapshot.

### 7. Verify on this laptop
- [x] Measured (below).
- [x] E2E with the real models (`scratchpad/e2e_phase8.py`, second station on :8201 against the dev API).
- [x] Browser walk-through by Saad (2026-11-20: "everything is working fine"): helmet off 5 s in front of the laptop → Safety tab + bell; cement bag in a zone → remove → suggestion → confirm.

## Deliverables

Three station pages each work with the laptop camera; real PPE violations (identified when the face is visible) on the Safety tab; materials suggestions confirmed into the ledger; one repo that Ayaan, Hadi and Saad all push to.

## Stretch

RTSP/IP camera source in the station (per camera role + project) · materials "Fast" auto-switch when idle · per-zone snapshot history.

## Risks / notes

- **Licence:** Hadi's weights + `ultralytics` are AGPL-3.0 — fine for the FYP, recheck before any commercial use (as with `buffalo_l`, non-commercial).
- **Privacy:** Hadi's public repo contains the project proposal PDF (personal data) — ask him to remove it / make the repo private. Not copied here.
- **Accuracy limits (Hadi's README):** hi-vis jackets often missed as vest → false "no vest"; head cut off by frame edge → "no helmet"; look-alike items can swap ids; scores from small web-photo sets, not site footage.
- **RAM:** torch + CLIP + OWLv2 + insightface together may not fit next to the dev stack; one page at a time + lazy loading, unload materials models when idle if needed.

## Verification log (2026-11-20)

| Check | Result |
|---|---|
| `ruff` + `mypy` (API 107 files) · station ruff · eslint + tsc | clean |
| API pytest | 146 passed (6 new in `test_materials_camera.py`) |
| Station pytest · Ayaan's suite · Hadi's `test_logic.py` · web vitest | 10 passed · 77 passed, 6 skipped · ok · 13 passed |
| `alembic upgrade → downgrade 0006 → upgrade`, `alembic check` | clean, no drift |
| `next build` | OK (`/station`, `/station/attendance`, `/station/safety`, `/station/materials`) |
| `seed_demo` into a scratch DB | OK; 1 pending suggestion (4 bags), 2 suggestion notifications |
| E2E real models: safety on InsightFace's group photo (3 people, no helmets/vests) | 3 violations after 5 s, one named via face ID, snapshots stored, worker linked |
| E2E real models: materials, zone tied to OPC Cement, 2 bags → empty floor | present → used after 2 accurate scans; suggestion 2 bags; confirm → ledger 10 → 8; zone *used*; bell has both types; device shows 3 camera roles |

**Speed / memory on this laptop (CPU, 12 threads, no GPU):**

| | |
|---|---|
| PPE model load · per frame | 2.0 s · 0.12–0.16 s; with face ID while someone is missing gear ~1.2 s for 3 people (face search ≤ 1/s per person) |
| Materials load YOLO + CLIP · OWLv2 (first run incl. download) | 96 s · 193 s (cached afterwards) |
| Materials per frame accurate · fast | 5.3–6.2 s · 0.3–0.4 s (Hadi's estimate for CPU was 8.3 s / —) |
| Fast mode on close-up cement bags | misses them (0 found vs 1–2 in accurate) — as Hadi's README says |
| Station RSS, face + PPE + materials all loaded | 2.3 GB |
