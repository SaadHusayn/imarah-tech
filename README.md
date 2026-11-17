# Imarah.Tech

Smart building ecosystem — FYP, FAST NUCES Karachi (2026–27).

This monorepo hosts **Module 2 — Construction Site Management** (workers, contractors, attendance, payroll records, insurance, materials, progress tracking, safety, reports). Module 2 also provides the platform base (auth, organizations, app shell) that other modules plug into.

## Layout

```
imarah-tech/
├── apps/
│   ├── api/        # FastAPI + PostgreSQL (modular monolith)
│   └── web/        # Next.js + TypeScript PWA
├── services/cv/    # CV service — attendance + safety gear (Ayaan), not in repo yet
├── docs/           # requirements, decisions, design, phases, CV spec + fixtures
├── infra/          # Postgres init (extensions, test DB)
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

Open http://localhost:3000/signup and register a company.

Other commands: `make test`, `make lint`, `make gen-api` (regenerate TS types after API changes), `make mock-cv` (mock CV backend on :8100 — see [docs/cv-fixtures](docs/cv-fixtures/README.md)), `make superadmin`, `make help`.

Everything in containers: `docker compose --profile full up --build`.

## Documentation

Start at [docs/README.md](docs/README.md). Current implementation phase: [docs/phases](docs/phases/README.md).

## Team

- Saad Hussain — platform, backend, database, frontend, deployment
- Ayaan Moeen — CV attendance + safety gear, data, reports (VLM)
- Hadi Abbas — AI / CV models
