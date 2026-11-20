# Imarah.Tech

Smart building ecosystem — FYP, FAST NUCES Karachi (2026–27).

This monorepo hosts **Module 2 — Construction Site Management** (workers, contractors, attendance, payroll records, insurance, materials, progress tracking, safety, reports). Module 2 also provides the platform base (auth, organizations, app shell) that other modules plug into.

## Layout

```
imarah-tech/
├── apps/
│   ├── api/        # FastAPI + PostgreSQL (modular monolith)
│   └── web/        # Next.js + TypeScript PWA
├── ml/
│   ├── face-attendance/  # Ayaan — face recognition for attendance (InsightFace buffalo_l)
│   └── site-monitoring/  # Hadi — safety gear (helmet/vest) + materials models
├── services/
│   └── cv-station/ # local station on the site laptop: runs the ml/ models, talks to the API
├── docs/           # requirements, decisions, design, phases, CV spec + fixtures
├── infra/          # Postgres init, backup/restore scripts, Render blueprint
├── docker-compose.yml
└── Makefile
```

## Run locally

Prerequisites: Docker (your user in the `docker` group), Python ≥ 3.12, Node ≥ 22.

```bash
make setup        # venv + pip install, npm install, copy .env files (first time)
make infra        # Postgres :5432 + RustFS S3 storage :9000 (console :9001)
make migrate      # apply DB migrations
make api          # API on http://localhost:8000  (docs: /docs)
make web          # web on http://localhost:3000  (in another terminal)
```

Open http://localhost:3000/signup and register a company — or load the demo organisation:

```bash
make seed-demo    # "Demo Builders": 6 logins (printed), 2 projects, 40 workers, 14 days of data
```

Cameras on this laptop: `make station-setup` once, then `make station` and open one of
http://localhost:3000/station/attendance · /station/safety · /station/materials
(see [docs/cv-station.md](docs/cv-station.md) and [docs/cv-site-monitoring.md](docs/cv-site-monitoring.md)).

One repo, three contributors (Saad, Ayaan, Hadi) — see [CONTRIBUTING.md](CONTRIBUTING.md).

Other commands: `make test`, `make lint`, `make backup` / `make restore f=…` (database dumps), `make gen-api` (regenerate TS types after API changes), `make mock-cv` (mock CV backend on :8100 — see [docs/cv-fixtures](docs/cv-fixtures/README.md)), `make superadmin`, `make help`.

Everything in containers (offline demo fallback): `make demo-up`, then `docker compose exec api python -m scripts.seed_demo`.

## Deployment

Not deployed yet. The plan — Vercel (web) + Render (API) + Supabase (Postgres + storage), env vars, cron jobs, free-tier limits, backups — is in [docs/deployment.md](docs/deployment.md). Demo flow: [docs/demo-script.md](docs/demo-script.md).

## Documentation

Start at [docs/README.md](docs/README.md). Current implementation phase: [docs/phases](docs/phases/README.md).

## Team

- Saad Hussain — platform, backend, database, frontend, deployment
- Ayaan Moeen — CV attendance + safety gear, data, reports (VLM)
- Hadi Abbas — AI / CV models
