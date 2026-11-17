# CV station

Local service that runs **Ayaan's face-attendance model** (`vendor/face-attendance`, git submodule) at the site
and connects it to the Module 2 backend. Full write-up: [`docs/cv-station.md`](../../docs/cv-station.md).

```bash
make station-setup     # from repo root: submodule, venv, deps, buffalo_l model
cp .env.example .env   # paste the device key from Settings → CV devices
make station           # http://127.0.0.1:8200  →  open http://localhost:3000/station
make dummy-ppe n=10    # fake PPE violations until the safety model is ready
.venv/bin/pytest -q    # station tests (fake engine, no model needed)
```

| Endpoint | |
|---|---|
| `GET /status` | project, model, enrolled faces, backend state, outbox, recent check-ins |
| `POST /frames` | multipart `image` + `mode` (`entry`/`exit`) → recognition result for the screen |
| `POST /sync` | gallery sync + heartbeat now |

`data/` (templates, sessions, outbox) and `models/` stay on the laptop and are git-ignored.
`buffalo_l` weights are non-commercial research only (Ayaan's specs §4a).
