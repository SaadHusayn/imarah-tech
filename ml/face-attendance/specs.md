# Ayaan's Component Specification (`specs.md`)

> **Version:** 1.4 | **Status:** v1.0 approved 20 Oct 2026; v1.1 hardware change (D18); v1.2 housekeeping; v1.3 model choice, Stage 1, service layer; **v1.4 = changes listed in "Changes in v1.4" below, all approved by Ayaan in chat**
> **Owner:** Ayaan | **Proposal date:** 10 Oct 2026 | **Demo target:** 10 Nov 2026

Tags: **[CONFIRMED]** Ayaan/proposal · **[PROPOSED]** awaiting approval · **[OPEN]** unresolved · **[VERIFIED]** checked against a cited source or by a recorded test run · **[NOT VERIFIED]** stated but not checked

---

## Changes in v1.4

1. **Sliding cooldown (D22):** repeat suppression now measures the gap since the LAST sighting, not since the first event. Found in live testing: the old rule logged a false anomaly on every frame once a worker stood at the camera for longer than the cooldown (section 5e, run 1).
2. **Multi-frame agreement (D23):** attendance is recorded only after N consecutive frames match the same worker within T seconds (placeholders N=3, T=5 s). Implements the "never one frame" rule of section 3.
3. **Live webcam test results** (section 5e): entry, exit, repeat handling and a no-face gap on one person.
4. **Test status:** 83 automated tests passing, last commit `3be2a82` (section 4b).
5. **Environment note:** the regular `opencv-python` 4.14.0.94 replaced the headless package on the dev PC for the live window (section 4a risk).
6. **Open items and A3 text updated.**

## Changes in v1.3

1. **Model choice (D19):** InsightFace `buffalo_l` is the working choice, at Ayaan's instruction (accuracy first, hardware not a selection criterion). YuNet+SFace is kept as the fast baseline. The final choice still waits for own-footage results. This replaces "YuNet+SFace first" in sections 4a and 5a.
2. **Stage 1 done on LFW** (section 5c) with results and caveats.
3. **Single-face behaviour (D20):** several faces in one frame means an alert and no attendance event.
4. **Attendance and service layer built and tested** (section 4b), with Karachi time (UTC+5) for day boundaries.
5. **Findings from testing** (section 5c): the largest-face rule fails on crowded images; loading only the detection and recognition modules gave about a 10x speedup with identical embeddings; detector `det_size` behaves differently at different face sizes.
6. **First-look calibration on 13 own photos** (section 5d). Indicative only.
7. **Open items updated** (section 5).

---

## 1. Scope

**[CONFIRMED]** Ayaan owns: face detection, face recognition, attendance logic (entry, exit, hours).

**[CONFIRMED]** Not Ayaan's: person detection, safety gear, material, crack integration, person/gear pipeline decision (Hadi); backend, DB, dashboards, deployment (Saad). Model API packaging is Hadi's per the proposal.

**[CONFIRMED]** Dataset collection/labelling is dropped. Only small self-recorded clips are used to measure accuracy.

**[CONFIRMED]** No training or fine-tuning. Pretrained models only. Changing this needs Ayaan's explicit approval.

## 2. Confirmed decisions

| # | Decision |
|---|---|
| D1 | Target hardware: two cameras (entry, exit), Raspberry Pi cameras, not yet available. |
| D2 | Both mounted at face height and framed on faces, not full bodies. |
| D3 | Presence is marked automatically by face recognition. No manual marking. |
| D4 | Exit = recognized face at exit camera closes that worker's open entry record. |
| D5 | Live processing required for the demo. |
| D6 | Test workers are the three team members. |
| D7 | Repo should be private. Non-commercial-only weights are acceptable. |
| D8 | Behaviour when face recognition fails is deferred. |
| D9 | Until Pi cameras arrive: develop and test with phone cameras and laptop camera (uploaded pictures and live video). Inference runs on the personal PC (the original 'university PC' here is SUPERSEDED by D18). |
| D10 | Enrollment = one-time registration of a worker's face(s) with name/ID, done by the contractor/manager. Enrollment includes helmet-on samples. |
| D11 | **[CONFIRMED by Ayaan; Hadi agreed (per Ayaan); Saad agreed to FastAPI module]** Ayaan provides an HTTP API for face enrollment, recognition and attendance. Saad builds the frontend (upload/live-camera page, enrollment screen) and calls it. Differs from the proposal, which gives API packaging to Hadi. |
| D12 | One face recognized at a time (single-face mode). See D20 for what happens when several faces appear. |
| D13 | Phase 1 attendance test: one laptop camera with an entry/exit toggle in the interface. |
| D14 | [Saad agreed] Backend generates `worker_id` at enrollment and sends it with enrollment data. Ayaan's module stores face templates against it. Saad stores names/profiles. |
| D15 | [Saad agreed] UTC ISO 8601 timestamps. Python + FastAPI, JSON over REST. |
| D16 | [CONFIRMED by Ayaan] Image upload first, live video afterward. Entry/Exit selected by the user in the demo. |
| D17 | [CONFIRMED by Ayaan; Saad agreed (per Ayaan)] Ayaan owns attendance logic (dedup, pairing, hours). Overrides Saad's offer to do it. Session storage in Ayaan's service, option A, CHOSEN by Ayaan; Saad agreed (reported by Ayaan). |
| D18 | [CONFIRMED by Ayaan, 20 Oct] University PC unavailable (issues, 2-3 days). Develop and test on Ayaan's personal PC (i3-1215U, 4 GB RAM, no discrete GPU), CPU inference. University PC deferred, optional. |
| D19 | **[CONFIRMED by Ayaan, v1.3]** Recognition model choice is driven by accuracy, not hardware. `buffalo_l` (InsightFace) is the working choice; YuNet+SFace is kept as the fast baseline. Final choice after own-footage evaluation (section 5a, Stage 2). D5 and A3 (speed targets) still apply and are NOT relaxed; see A3. |
| D20 | **[CONFIRMED by Ayaan, v1.3]** Several faces in one frame: record nothing and return an alert so the worker can adjust. Site procedure: each worker stands on a floor marker; other workers wait behind a line so only one face is visible. No attendance event is created from a multi-face frame. Enrollment photos with no face or several faces are rejected. |
| D21 | **[CONFIRMED by Ayaan, v1.3]** Attendance storage is SQLite in Ayaan's service (templates and sessions). "Day" for day-end handling is Karachi local time, UTC+5 (fixed offset, **[CONFIRMED by Ayaan]**). Stored timestamps stay UTC. A worker may have several sessions per day. |
| D22 | **[CONFIRMED by Ayaan]** Sliding cooldown. Every sighting of a worker at a camera mode refreshes a last-seen time. A repeat is ignored while the gap since the last sighting is below the cooldown AND the earlier state still holds (entry repeat needs an open session; exit repeat needs no open session). Only a real gap of cooldown length or more produces a new event or a logged anomaly. Replaces the earlier rule that counted the cooldown from the first event only. |
| D23 | **[CONFIRMED by Ayaan]** Multi-frame agreement. Attendance is recorded only when N consecutive frames are matched to the same worker and the span from the oldest to the newest of those frames is at most T seconds. Any other frame (different worker, `unknown`, `uncertain`, `no_face`, `multiple_faces`) resets the streak. Tracked separately per camera mode. Before confirmation the frame result is `matched` with action `pending_confirmation` and nothing is recorded. N and T are required parameters with no defaults; **placeholders N=3, T=5 s are used in the live test and are NOT calibrated.** |

**[VERIFIED from screenshot]** University PC: Windows 11 Pro 25H2 (build 26200.8246), i7-14700, 32 GB RAM, 20 GB GPU memory, "Multiple GPUs installed", 2.29 TB storage (300 GB used). **[PENDING]** NVIDIA driver, CUDA, Python version (`nvidia-smi`, `python --version`). Deferred (B1).

## 3. Proposed pipeline

Per camera: frame source → face detection → (single-face check) → alignment → embedding → match against enrolled gallery → identity decision → attendance logic → event. Identity decision uses agreement over several frames (never one frame): built in the service layer (D23) and checked live on one person (5e). Not yet checked live with an unknown person or two faces.

Identity outcomes: `matched(worker_id)` / `unknown` / `uncertain`. Frame-level outcomes: `no_face` / `multiple_faces`. No forced matches.

## 4. Recognition and attendance rules (Ayaan owns; Saad agreed)

Ayaan's service: enroll faces, recognize one face per request, own attendance sessions (dedup, entry/exit pairing, hours, anomalies), expose read endpoints. Saad's backend: worker profiles, dashboards; reads attendance from Ayaan's service. **[CHOSEN by Ayaan, option A]** Sessions stored in Ayaan's service, single source of truth.

- Request: image + camera mode `entry` or `exit` (user-selected in the demo).
- Outcomes: `matched(worker_id)` / `unknown` / `uncertain`, plus `no_face` / `multiple_faces`. No forced matches.
- Entry, `matched`, no open session -> open session.
- Entry, open session, gap since the last entry sighting below the cooldown -> ignored (no duplicate), last-seen refreshed.
- Entry, open session, gap of the cooldown or more since the last entry sighting -> no new session, anomaly `entry_while_open` logged.
- Exit, `matched`, open session -> close; hours = exit - entry. Exit earlier than entry is rejected as invalid input.
- Exit, no open session, gap since the last exit sighting below the cooldown -> ignored, last-seen refreshed (covers standing at the camera after a close).
- Exit, no open session otherwise -> anomaly `no_open_session` logged (once per real gap, not once per frame). No session is fabricated.
- Entry, then exit, then entry again within the cooldown -> the second entry opens a new session (the repeat check only applies while the earlier state still holds).
- Session open at day end -> `INCOMPLETE`, flagged, no hours computed (policy TBD, see open items).
- `unknown` / `uncertain` / `no_face` / `multiple_faces` -> no attendance event.
- Timestamps: UTC ISO 8601; timezone-less timestamps are rejected.
- Attendance is recorded only after N consecutive matching frames within T seconds (D23).
- Numeric parameters (match threshold, unknown threshold, runner-up margin, cooldown, day-end cutoff, confirm frames N, confirm window T) are required arguments with NO defaults. Values are set after testing on own footage.
- Live video added after image upload works.

### Identity decision rule (built, `recognition.py`)

Per worker the best template score counts. Score below `unknown_threshold` -> `unknown`. Score at or above `match_threshold` AND ahead of the next-best worker by at least `margin` (or only one worker enrolled) -> `matched`. Everything else -> `uncertain`. Templates are only compared with templates from the same model.

## 4a. Model candidates and licenses

| Model | Code license | Weights license | Status |
|---|---|---|---|
| YuNet (face detector, OpenCV Zoo) | MIT | MIT (all files in its directory) | [VERIFIED] OpenCV Zoo model README |
| SFace (recognizer, OpenCV Zoo) | Apache-2.0 | Apache-2.0 per zoo | [VERIFIED] zoo-level license. Training-data terms NOT checked. |
| InsightFace (`buffalo_*`: SCRFD detector + ResNet-50 ArcFace recognizer in `buffalo_l`) | MIT | Non-commercial research only; vendor says to contact them for licensing of the buffalo pack | [VERIFIED] InsightFace GitHub/PyPI |

**[CONFIRMED, D19]** Working choice: `buffalo_l`. Baseline: YuNet+SFace. D7 makes the InsightFace restriction acceptable, but it blocks any later commercial use. If `buffalo_l` fails the criteria on own footage, a larger InsightFace pack (e.g. `antelopev2`) is the next candidate; its contents and license are **[NOT VERIFIED]**.

**[NOT VERIFIED]** Training-data terms of the SFace weights. Acceptable for a private academic FYP; recheck before any distribution.

**[RISK, third-party claim]** One mirror's README says the fixed-shape YuNet 2023mar file works with OpenCV 4.x but OpenCV 5.x needs a newer variant. Not checked against official docs. Mitigation: OpenCV 4.x pinned.

**[RISK, environment]** Installing `insightface` pulls in the full `opencv-python` (5.x), which overwrites the pinned `opencv-python-headless` 4.14.0.94 in the shared `cv2` folder. Fix applied: uninstall both, reinstall `opencv-python-headless==4.14.0.94`, check `cv2.__version__` prints 4.14.0. Repeat after any fresh install from `requirements.txt`. **Current state on the dev PC (v1.4):** for the live preview window, the headless package was replaced by the regular `opencv-python==4.14.0.94` (it has `imshow`); `cv2.__version__` is 4.14.0 and all tests pass. `requirements.txt` still lists the headless package, so it does not match the current environment. Decide which to pin before packaging (a server would normally use headless).

Cross-check hashes (from a third-party mirror, not a trust root): YuNet 8f2383e4...2fa4, SFace 0ba9fbfa...4e79.

## 4b. Built and tested (as of last push, commit `3be2a82`)

| Module | Purpose | Status |
|---|---|---|
| `face_engine.py` | YuNet detection + SFace embedding | built, tested |
| `insightface_engine.py` | `buffalo_l` detection + embedding; loads only `detection` and `recognition` modules; model folder from `INSIGHTFACE_HOME` | built, tested |
| `enrollment_store.py` | SQLite templates, several per worker, tagged with the model that made them | built, tested |
| `recognition.py` | matched / unknown / uncertain decision, no default thresholds | built, tested |
| `attendance.py` | sessions, sliding cooldown with a `last_seen` table (D22), anomalies, incomplete flagging, hours | built, tested |
| `service.py` | `enroll` and `process`, `no_face` / `multiple_faces` handling and alert text, multi-frame agreement (D23, per-mode streak tracking in memory) | built, tested |

**[VERIFIED]** 83 automated tests passed on the personal PC. **[VERIFIED]** A smoke test (`scripts/smoke_service.py`, committed, run before D22/D23 with single-frame confirmation) ran the real `buffalo_l` engine through the service on sample photos: entry opened a session, exit an hour later closed it with exactly 3600 s, a second worker matched, a blank image returned `no_face`. This is a plumbing check, not an accuracy test. `scripts/live_test.py` (committed) is the webcam dev tool behind section 5e; it uses in-memory databases and placeholder thresholds. The benchmark and diagnostic scripts under `scripts/` are not committed.

**Not built yet:** HTTP API (D11), automatic day-end call (the service must call `mark_incomplete_before(start_of_local_day_utc(now, 5))`), handling of small background faces (see open items), persistence of the multi-frame streak across restarts (it lives in memory; sessions and last-seen times are in SQLite), a decision on running embedding on only some live frames.

## 5. Open items

1. **[OPEN]** Pi camera hardware (model, resolution, low light) and Pi-to-PC transport. Deferred until cameras exist. Phone-camera results will be optimistic and must be re-validated on Pi footage.
2. **[OPEN]** Who builds the upload/live-camera interface and the contractor enrollment screen (assumed Saad). Ayaan provides the recognition and enrollment functions behind them.
3. **[OPEN]** Number of enrollment samples per worker. Templates are stored in Ayaan's module (SQLite), keyed by Saad's `worker_id` (D14, D21).
4. **[OPEN]** Saad's contract: camera ownership, canonical worker ID, events vs sessions, transport, timestamps (UTC), errors, idempotency, versioning. **The API contract draft for Saad has been deferred at Ayaan's request; Saad cannot build against it until it exists.**
5. **[OPEN]** Supervisor's consent/biometric requirements for team data. **[CONFIRMED by Ayaan]** The volunteers have agreed to their photos being used for the project test.
6. **[OPEN]** Acceptance thresholds (R-012), match/unknown thresholds, margin. Set from own footage (section 5a).
7. **[OPEN]** Day-end handling policy for `INCOMPLETE` sessions (flagged only; no hours computed). Cooldown (30 s), day-end cutoff (local midnight), confirm frames N (3) and confirm window T (5 s) are placeholders to be set after testing on real footage, not confirmed values.
8. **[OPEN]** Background faces: workers behind the line may still appear as small faces and would trigger `multiple_faces` (D20). A possible fix is to ignore faces much smaller than the largest; the cutoff depends on camera mounting and needs real frames.
9. **[OPEN]** Which detector `det_size` to use (320 vs 640). Each fails in different cases (section 5c). Decide on webcam frames.
10. **[OPEN]** Face selection rule for live frames. LFW used "face nearest the centre", which is valid only because LFW images are centred on the subject. D20 avoids the question by rejecting multi-face frames.
11. **[OPEN]** Time remaining before the 10 Nov 2026 demo must be recomputed from the actual current date.
12. **[OPEN]** Not yet tested live (Ayaan will do these later with volunteers): an unenrolled person in front of the camera (the live A1 check), two faces in the frame (D20 alert and no event), helmet, dim light, distance.
13. **[OPEN]** Whether live recognition at about 2 per second meets the "10 FPS live" part of A3, or whether detection should run on every frame and embedding only on some. Ayaan to decide.

## 5a. Test plan and acceptance criteria [CONFIRMED by Ayaan as acceptable, "I think"]

Test data: laptop-camera recordings and phone photos of the 3 team members plus several non-enrolled volunteers (unknown faces, with consent). Rotate who is enrolled/unknown. Conditions: helmet on/off, distance, normal/dim light. Benchmark: `buffalo_l` is the working choice, YuNet+SFace the baseline (D19). Compare both on own footage and choose by accuracy; speed is checked separately against A3.

Pass criteria (on the test set):
- A1: No unknown person attributed to a worker.
- A2: >= 95% of enrolled-worker samples identified correctly at the chosen threshold.
- A3: < 1 s per recognition; >= 10 FPS live. NOT yet measured on the demo machine. Indicative numbers only (section 5c): about 0.45 s per image for `buffalo_l` with two modules (20 small images, one run) and about 0.02 s for SFace. 10 FPS is not met by `buffalo_l` at that speed. Live webcam runs (5e, 640x480, `det_size` 320) showed about 400-700 ms per matched frame (about 2 per second) and about 30 ms per frame when no face is present; `det_size` 640 took about 0.6-1.1 s per frame with bursts of 2.2-2.7 s. Not measured under controlled conditions. Live video may need recognition on a subset of frames; not decided.
- A4: No duplicate attendance event within the cooldown window.

If criteria fail, report evidence and ask before any training or scope change.

### Test data stages [CONFIRMED by Ayaan]

- **Stage 1:** public face dataset (LFW) for pipeline sanity checks, rough speed and a quick model comparison only. Not used to judge acceptance criteria. DONE, see 5c.
- **Stage 2:** own footage (team + consenting volunteers) for the acceptance criteria A1-A4. Started with a first look (5d); real evaluation needs more photos.

**Stage 1 data source:** LFW from the Hugging Face repo `marcelohaps/lfw` (a third-party repackaging, license field "other"; the card says to check the original terms before redistributing). **[NOT VERIFIED]** LFW's own terms (the official page did not open). Used locally and privately, git-ignored, not redistributed. Datasets may overlap with pretrained models' training data, so Stage 1 scores are optimistic.

## 5b. Blockers before implementation start

- B1: DEFERRED (university PC unavailable, see D18).
- B2: ~~Saad's answers~~ RESOLVED (defaults accepted, see D14-D16). Detailed schema still to be written and reviewed by him.
- B3: RESOLVED. Saad and Hadi agreed Ayaan builds the HTTP API (Hadi's agreement reported by Ayaan).

**[VERIFIED]** Personal PC: Windows, Python 3.13.5 (Anaconda `python`), project venv at `D:\fyp\face-attendance\.venv` on Python 3.14.0, git 2.55.0, about 3.7 GB RAM total with only a few hundred MB free during heavy runs, C: nearly full, D: used for everything (pip cache/temp redirected, models in `D:\fyp\insightface`, LFW in `data\lfw`). Current pins include fastapi 0.152.0, numpy 2.5.4, opencv-python-headless 4.14.0.94, onnxruntime 1.31.0, pytest 9.1.1, insightface 2.1, onnx 1.23.2 (full list in `requirements.txt`). Webcam: not yet reported.

## 5c. Stage 1 results (LFW) and findings

**Setup:** 6000 official verification pairs (3000 same, 3000 different, 10 folds), 7701 unique images, 250x250, unaligned. Cosine similarity. Pair accuracy is at the best threshold on the same pairs it is tested on (in-sample, optimistic). "Face rule" = which face is used when several are detected; "centre" = nearest the image centre.

| | SFace, fold 1 | SFace, all 10 folds | buffalo_l (`det_size` 320), fold 1 | buffalo_l (`det_size` 640), fold 1 |
|---|---|---|---|---|
| Images with no face | 4 of 807 | 70 of 7701 | 0 of 807 | 0 of 807 |
| Pairs scored | 593 / 600 | 5885 / 6000 | 600 / 600 | 600 / 600 |
| Same-person mean / min | 0.660 / 0.182 | 0.652 / -0.187 | 0.680 / 0.158 | 0.680 / 0.165 |
| Different-person mean / max | 0.075 / 0.305 | 0.084 / 0.404 | 0.002 / 0.212 | 0.003 / 0.197 |
| Best-threshold accuracy (scored pairs) | 99.5% | 99.2% | 99.8% | 99.8% |
| Accuracy counting skipped pairs as wrong | 98.3% | 97.3% | 99.8% | 99.8% |
| Same-person accepted at 1% false accepts | 99.7% | 98.8% | 100% | 100% |
| Median time per image | 24 ms | 24 ms | see findings | 1680 ms (full run, variable) |

**Reading:** buffalo_l was ahead on fold 1 and found a face in every image. Only fold 1 was run for buffalo_l, so it is not matched to the 10-fold SFace numbers. Fold 1 was slightly flattering for SFace (all folds are worse). LFW is easy, probably close to the models' training data, and has no helmets, dim light or Pi-camera quality. It shows that both pipelines work, not that the criteria pass. No further LFW runs are planned; Stage 1 is closed.

**Findings:**
1. **Largest-face rule fails on crowded images.** The first buffalo_l run (largest face) looked worse than SFace. On the 10 worst same-person pairs, all 10 had a different face chosen in one image (a neighbour or bystander); using the centre-nearest face moved scores from about 0 to 0.58-0.80. SFace results were identical under both rules. This is why D20 rejects multi-face frames.
2. **Loading only `detection` and `recognition` gave about a 10x speedup with identical embeddings.** On 20 images: median 451 ms (two modules) vs 4581 ms (full pack with age/gender and two landmark models), embedding agreement 1.0000. Memory was nearly exhausted during both runs (265-492 MB free), so the exact numbers are not clean. The 1680 ms median in the 640 benchmark varied during the run (about 0.7 s per image early, about 1.9 s later); cause not found (thermal throttling and memory pressure are guesses, unchecked).
3. **`det_size` behaves differently by face size.** On one tight 236x299 crop, `det_size` 640 found no face while 160, 320 and 480 did; on one photo digitally shrunk onto a 1280x720 canvas, 320 lost the face at some sizes while 640 found it at all sizes down to about 30 px wide. Similarity to the reference stayed about 0.60-0.66 from 320 px down to about 40 px wide and dropped to 0.564 at 30 px. One person, one photo, synthetic scaling: indicative only. No setting is chosen.
4. SFace's detector threshold of 0.9 missed one valid close-up (score 0.892).

## 5d. First-look calibration on own photos (13 photos)

**Data:** 3 team members (person1: 4 photos, person2: 3, person3: 2 including 1 helmet-on), 4 volunteers (1 photo each, `v1`-`v4`), jpeg and png, no dim-light photos. All 13 had exactly one usable face at both `det_size` 320 and 640. Method: each enrolled photo compared with the other enrolled photos (leave-one-out); volunteers compared with all enrolled photos.

| | `det_size` 320 | `det_size` 640 |
|---|---|---|
| Same-person scores (n=9) | 0.629 to 0.752 | 0.635 to 0.764 |
| Enrolled vs a different team member, highest | 0.171 | 0.171 |
| Volunteers vs enrolled, highest | 0.292 (`v4` vs person1) | 0.285 (`v4` vs person1) |
| Lowest same-person minus highest different/unknown | +0.337 | +0.350 |

**Reading (indicative only):** the pipeline works on the team's faces, including one helmet photo (0.629-0.638 against person3's other photo, well above any different-person score) and a 43 px-wide face. **`v4` vs person1 reached about 0.29, higher than any different-person pair in the LFW fold 1 run. Ayaan states they are different, unrelated people; the cause is unexplained** (pose, expression, image quality and facial structure are unchecked guesses). It implies the match threshold must be well above 0.3 and that risk grows with the number of enrolled workers. The 9 same-person scores are not 9 independent tests (person3 has 2 photos, so two scores are one pair seen from both sides). **No thresholds are set and A1/A2 are not evaluated.** Needed for a real evaluation: about 10+ photos per team member across helmet, dim light, distance and angle, and at least 5 different volunteers.

## 5e. Live webcam tests (`scripts/live_test.py`)

**Setup:** laptop webcam at 640x480, one person (Ayaan), in-memory databases, `buffalo_l` with two modules, placeholder thresholds (match 0.4, unknown 0.2, margin 0.1), cooldown 30 s. The worker enrolled 2-3 frames in the same sitting and the same light as the test frames, so scores are optimistic.

| Run | Rule under test | What happened |
|---|---|---|
| 1 | single-frame confirmation, cooldown counted from the first event | Entry opened 1 session, then 11 `entry_while_open` anomalies were logged from frames of the same person standing there. After the exit closed the session (227.5 s, matching the timestamps), every frame at `det_size` 640 was logged `no_open_session` (about 30 frames). **Flaw found** and fixed by D22. Median 767 ms over 47 frames, max 2697 ms. |
| 2 | sliding cooldown (D22) | 289 frames: 1 `opened`, 1 `closed` (82.3 s), all other frames `ignored_repeat`, `anomalies: []`. Scores 0.54-0.86. Median 494 ms, max 2424 ms; three bursts of 1.6-2.4 s over 4-5 frames each (cause unknown). |
| 3 | sliding cooldown + multi-frame agreement N=3, T=5 s (D23) | Entry: 2 `pending_confirmation`, then `opened`, then `ignored_repeat`. About 60 `no_face` frames while out of view, then the streak restarted (2 pending) and the third frame was `ignored_repeat`, not a second session. Exit: 2 pending, `closed` (22.1 s), `ignored_repeat`. `anomalies: []`. Scores 0.56-0.90. |

**Reading (indicative only):** the attendance logic behaved as designed on real frames, including standing at the camera for minutes, a gap in view, and entry-to-exit. Speed: matched frames took roughly 400-700 ms at `det_size` 320; `no_face` frames about 30 ms. The reported "median 36 ms" in run 3 is misleading because about half the frames were `no_face`. The split between detection and embedding cost is inferred from these timings and not measured separately. All results are one person, one sitting, same-session enrollment.

**Not covered:** an unenrolled person (A1), two faces (D20), helmet, dim light, distance, a second enrolled worker (no wrong-worker test), Pi-camera quality. See open item 12.

## 6. Metrics

Identification rate, false-match rate, unknown-rejection rate, duplicate-event rate, missed entry/exit, duration error, latency, FPS, memory. Measured per camera on team clips. Thresholds approved before final evaluation. Also count no-face and multi-face frames, since a worker the system cannot see is a missed event.

## 7. Privacy

Local inference only. No raw faces, embeddings or credentials in logs. Backend receives `worker_id` and minimum status only. Team-member data only, with consent. Test photos live under `data\` (git-ignored); the LFW copy and cached embeddings are local and not redistributed.

## 8. Risks

Helmet/shadow occlusion · Pi camera quality and low light · stream latency over the network · wrong-worker match (grows with workforce size) · background faces blocking check-ins (D20) · late Saad contract · small test set · `buffalo_l` speed vs A3 and D5 · limited RAM on the demo PC · OpenCV version overwritten by `insightface` install · time to demo (see open item 11).

## 9. Definition of done

License and provenance documented · models benchmarked on real footage (Pi cameras when available) · attendance rules tested on normal and adverse scenarios · unknown/uncertain never attributed to a worker · duplicates handled · Saad approves and tests the contract · setup verified on the demo machine · tests actually run and recorded · limitations stated.

## Review gate

Ayaan approved v1.0. v1.3 entries were approved in chat and v1.3 was committed. For v1.4 Ayaan approved D22 (sliding cooldown), D23 (multi-frame agreement) and the spec update. Changes after this need a new version and his approval.
