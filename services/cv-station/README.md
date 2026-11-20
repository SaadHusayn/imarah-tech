# CV station

Local service on the site laptop. Runs the team's models from `ml/` and connects them to the Module 2
backend with one device key. One page per camera role (D-061), laptop camera, one at a time:

| Page (web app) | Model | Sends |
|---|---|---|
| `/station/attendance` | Ayaan's face attendance (`ml/face-attendance`) | entry/exit events |
| `/station/safety` | Hadi's safety gear (`ml/site-monitoring`, YOLOv8s) + Ayaan's face ID | safety violations + snapshot |
| `/station/materials` | Hadi's materials (YOLO11s + OWLv2 + CLIP) | counts, zone states, used items → suggested consumptions |

Write-ups: [`docs/cv-station.md`](../../docs/cv-station.md) (attendance) ·
[`docs/cv-site-monitoring.md`](../../docs/cv-site-monitoring.md) (safety + materials).

```bash
make station-setup     # from repo root: venv, deps (CPU torch too), buffalo_l model
cp .env.example .env   # paste the device key from Settings → CV devices
make station           # http://127.0.0.1:8200  →  open http://localhost:3000/station/attendance
make dummy-ppe n=10    # fake PPE violations without a person in front of the camera
.venv/bin/pytest -q    # station tests (fake engines, no model needed)
```

| Endpoint | |
|---|---|
| `GET /status` | project, models, enrolled faces, backend state, queues, recent events |
| `POST /frames` | attendance: multipart `image` + `mode` (`entry`/`exit`) |
| `POST /safety/start` · `POST /safety/frames` | load the PPE model · multipart `image` → people, states, sent violations |
| `POST /materials/start` · `POST /materials/frames` | load the materials models · multipart `image` + `mode` (`accurate`/`fast`) |
| `GET/PUT /materials/zones` | storage zones for this camera (saved in the backend) |
| `POST /materials/reset` | forget item ids + zone history for this camera |
| `POST /sync` | gallery sync + heartbeat now |

`data/` (templates, sessions, outboxes, materials tracking state) and `models/` stay on the laptop and are
git-ignored. Licences: `buffalo_l` weights non-commercial research only; Hadi's weights and `ultralytics` AGPL-3.0.
