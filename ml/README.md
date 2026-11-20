# ml/ — the team's model code

| Folder | Owner | What | Origin |
|---|---|---|---|
| [`face-attendance/`](face-attendance/) | Ayaan | Face recognition + entry/exit sessions (InsightFace `buffalo_l`) | his `face-attendance` repo @ `3e575af` |
| [`site-monitoring/`](site-monitoring/) | Hadi | Safety gear (helmet/vest, YOLOv8s) and materials (YOLO11s + OWLv2 + CLIP) | his `FYP-I` repo @ `8d6a5db` |

Both are plain Python packages under `src/` (no HTTP). The CV station (`services/cv-station`) imports them
and does everything around the model: camera frames from the web pages, tracking, rules, talking to the
backend. So you can change model internals here without touching the backend, as long as the function
signatures the station calls stay the same:

- `face_attendance.service.FaceAttendanceService` (`enroll`, `process`) and `face_attendance.recognition.recognize`
- `site_monitoring.ppe.PpeModel.analyze(img) -> {"people": [...], ...}`
- `site_monitoring.materials.MaterialsModel.analyze(img, state, zones, names, confirm, accurate) -> {"items", "zones", "counts"}`

Tests: `make test` runs both folders' tests. Weights: Hadi's two `.pt` files are committed (`site-monitoring/models/`);
`buffalo_l` (Ayaan) and OWLv2/CLIP (Hugging Face) are downloaded by `make station-setup` / on first use.
Licences: `buffalo_l` non-commercial research only; Hadi's weights and `ultralytics` AGPL-3.0.
