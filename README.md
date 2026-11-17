# Imarah.Tech

Smart building ecosystem — FYP, FAST NUCES Karachi (2026–27).

This monorepo currently hosts **Module 2 — Construction Site Management** (workers, contractors, attendance, payroll records, insurance, materials, progress tracking, safety, reports). Module 2 also provides the platform base (auth, organizations, app shell) that other modules will plug into.

## Repository layout (planned)

```
imarah-tech/
├── apps/
│   ├── web/        # Next.js + TypeScript PWA (frontend)
│   └── api/        # FastAPI + PostgreSQL (backend, modular monolith)
├── services/
│   └── cv/         # CV service — attendance + safety gear (owner: Ayaan)
├── docs/           # Requirements, decisions, design, phases
└── docker-compose.yml
```

## Documentation

Start at [docs/README.md](docs/README.md).

## Team

- Saad Hussain — platform, backend, database, frontend, deployment
- Ayaan Moeen — CV attendance + safety gear, data, reports (VLM)
- Hadi Abbas — AI / CV models
