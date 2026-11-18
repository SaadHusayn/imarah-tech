# Phase 7 — Hardening, Deployment, Demo

**Goal:** stable, seeded, hosted system plus a rehearsed demo; local fallback ready.

**Target:** Day 7 · **Branch:** `feature/phase-7-hardening` · **Depends on:** all · **Status:** ✅ hardening + demo prep done (2026-11-18) · ⏸ hosting **deferred** by Saad — plan written in [`deployment.md`](../deployment.md) (D-057)

## Tasks

### Hardening
- [x] Tenancy + permission suites: new `test_phase2_to_6_resources_are_isolated` probes 25 reads + 9 writes across orgs (all 404) and lists/dashboards (empty).
- [x] Security pass: rate limits (login/signup/refresh/password/CV) with 429 + `Retry-After`; API headers (CSP, COOP, no-store, HSTS in prod); `/docs` off in prod; generic 500 body; SQL params hidden in prod logs; web Permissions-Policy + framing CSP; cookie already `HttpOnly` + `Secure` (prod) + `SameSite=Lax` + path-scoped; uploads already magic-byte/Pillow-verified with decompression-bomb guard; log lines audited — no PII.
- [x] Performance: 200-worker attendance sheet — load 0.10 s, save 0.29 s, R1 month 0.16 s (`tests/test_performance.py`, NFR-06 < 2 s). No new indexes needed.
- [x] Error states: app-level error boundary with retry, global error page, 404 page. Empty/loading states already on every screen.
- [ ] 360 px + dark-mode visual pass — **needs Saad in the browser** (checklist in demo-script prep).
- [x] Snapshot retention (NFR-05): CV snapshots/face crops purged after the org's retention (default 90 days), jobs loop + `POST /internal/jobs/snapshot-retention/run`.
- [x] Final seed script `scripts/seed_demo.py` (`make seed-demo`) — full §5 dataset incl. a finalized, partly paid payroll run.
- [x] Reproducible installs: `apps/api/constraints.txt` (tested versions) used by Docker, CI and `make setup`; CI coverage gate 80 % (91.8 % now) and station lint job.
- [x] DB engine: pooler-safe (`prepare_threshold=None` on :6543), bounded pool for free Postgres.

### Deployment (deferred — documented, not executed)
- [ ] Supabase project, pooler URLs, private bucket + S3 keys → `deployment.md` §3.2
- [ ] Render Docker service, env vars, health check → §3.3, `infra/render.yaml`
- [ ] Vercel web, `API_URL` → §3.4
- [ ] cron-job.org jobs + keep-warm → §3.6
- [ ] Seed hosted DB, smoke test every role → §3.5, §3.8
- [ ] CV laptop pointed at hosted API → §3.7
- [ ] Verify free-tier limits on the day → §6

### Demo
- [x] Demo script (`docs/demo-script.md`): roles, story flow, prep checklist, likely questions.
- [ ] Rehearse twice; time it (log table in the script).
- [x] Local fallback: `make demo-up` + seed inside the API container.
- [x] Backup: `make backup` / `make restore` (round-trip tested; restore refuses a non-empty DB).

### Docs
- [x] README (seed, station, backup, demo fallback, deployment link); docs index; decisions D-057…D-059.

## Deliverables

Hardened app, demo dataset in one command, rehearsable script, offline fallback, and a step-by-step deployment plan ready to execute.

## Verification log (2026-11-18)

| Check | Result |
|---|---|
| `make lint` | clean (ruff, mypy 105 files, eslint, tsc, station ruff) |
| API pytest + coverage | 140 passed · 91.8 % (gate 80 %) |
| Tenancy probes (Phase 2–6) | 34/34 → 404; lists/dashboard empty |
| Rate limit test | 11th bad login → 429 with `Retry-After`; 31st bad CV key → 429 |
| Performance (200 workers) | load 0.10 s · save 0.29 s · R1 0.16 s |
| `seed_demo` on a fresh DB | all steps ✓; 19 unread alerts for admin; labour Rs 161,200 from the finalized run; Tower A 27 % of budget; CV rows with *short hours* / *missing exit* flags; contractor sees 13 workers / Rs 3.9 M due; viewer sees no money |
| Backup → restore round trip | OK; second restore refused (non-empty target) |
| Docker images | web ✓; API ✓ with pinned constraints + pip timeout/retries (an earlier build hung for hours on a dropped connection). Fresh container on an empty DB: 6 migrations at start, `/readyz` ready, `seed_demo` inside the container ✓, admin login 200, R9 PDF 200 (WeasyPrint in the image) |
