# Phase 7 — Hardening, Deployment, Demo

**Goal:** stable, seeded, hosted system plus a rehearsed demo; local fallback ready.

**Target:** Day 7 · **Branch:** `feature/phase-7-deploy` · **Depends on:** all

## Tasks

### Hardening
- [ ] Run full tenancy + permission test suites; fix gaps.
- [ ] Security pass: headers, CORS, cookie flags, rate limit on login + CV endpoints, upload validation, no secrets/PII in logs.
- [ ] Performance check: attendance sheet with 200 workers (NFR-06); add indexes if needed.
- [ ] Error/empty/loading states on all screens; 360 px pass; dark mode pass.
- [ ] Final seed script (`seed_demo.py`) — full demo dataset (see `04-data-model.md §5`).

### Deployment
- [ ] Supabase: project, Postgres (pooler + direct URLs), private storage bucket + S3 keys.
- [ ] Render: api Docker service, env vars, pre-deploy `alembic upgrade head`, health check `/healthz`.
- [ ] Vercel: web (root `apps/web`), `API_URL` env, rewrite verified (cookie, uploads size).
- [ ] External cron (cron-job.org) → `/internal/jobs/*` + keep-warm before demo.
- [ ] Seed hosted DB; smoke test every role.
- [ ] CV laptop pointed at hosted API; run scenarios.
- [ ] Verify current free-tier limits (sleep, pause, storage quotas) and note in `03-architecture.md`.

### Demo
- [ ] Demo script (`docs/demo-script.md`): roles, story flow (setup → attendance (manual + CV) → payroll → materials → progress/DPR → safety (CV) → dashboards/reports).
- [ ] Rehearse twice; time it.
- [ ] Local fallback: `docker compose up` + seeded DB on demo laptop.
- [ ] Backup: `pg_dump` of hosted DB after seeding.

### Docs
- [ ] Update README (setup, run, deploy), mark phases done, log deviations in decision log.

## Deliverables

Hosted URL working for all roles; demo script rehearsed; local fallback tested.
