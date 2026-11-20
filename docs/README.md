# Imarah.Tech — Module 2 (Construction Site Management) Docs

Living documentation for the pre-coding and implementation phases.

## Process

1. **Discovery** — read proposal, capture facts, raise questions. ✅
2. **Decisions** — answer questions, record decisions (ADRs). ✅
3. **Requirements** — SRS-lite: actors, use cases, functional / non-functional requirements. 🟡 draft
4. **Design** — architecture, data model (ERD), API contract. 🟡 draft
5. **Planning** — phases, milestones, task breakdown, Definition of Done. 🟡 draft ← *review*
6. **Implementation** — only after phases 1–5 are signed off. 🟢 in progress (Phases 0–7 done; hosting deferred — see deployment.md)
7. **Deployment & evaluation.**

## Index

| File | Purpose | Status |
|---|---|---|
| [00-project-context.md](00-project-context.md) | Facts extracted from the proposal | Draft |
| [01-open-questions.md](01-open-questions.md) | Questions for the team, with recommendations | All answered |
| [cv-integration.md](cv-integration.md) | How CV attendance + safety gear plug into Module 2 (for meeting w/ Hadi) | Draft |
| [cv-spec-for-ayaan.md](cv-spec-for-ayaan.md) | CV service spec + API contract handed to Ayaan | v1.2 (implemented) |
| [cv-station.md](cv-station.md) | How Ayaan's face-attendance code runs in Module 2 (station service, run steps, verification) | ✅ working |
| [cv-site-monitoring.md](cv-site-monitoring.md) | How Hadi's safety-gear + materials models run in Module 2 (pages, rules, contract v1.2, numbers) | ✅ working |
| [02-requirements.md](02-requirements.md) | Actors, permissions, FR / NFR, business rules | Draft v0.1 (open points P1–P6) |
| [03-architecture.md](03-architecture.md) | Containers, repo layout, auth, tenancy, jobs, deploy | Draft v0.1 |
| [04-data-model.md](04-data-model.md) | ERD, tables, constraints | Draft v0.1 |
| [05-api-contract.md](05-api-contract.md) | REST endpoint catalogue + conventions | Draft v0.1 |
| [deployment.md](deployment.md) | How we will host it: Vercel + Render + Supabase, env vars, cron, limits, backups, local fallback | Plan (not deployed) |
| [brand.md](brand.md) | Fonts, colour palette, type scale (from the imarah.tech site) | Active |
| [demo-script.md](demo-script.md) | 15-minute demo flow, logins, prep checklist, likely questions | Ready to rehearse |
| [decisions/](decisions/) | Decision log + ADRs | Active |
| [phases/](phases/README.md) | Phase plan (0–7) with tasks + Definition of Done | Phase 0–7 ✅ · deploy when ready |
| [cv-fixtures/](cv-fixtures/README.md) | Mock CV backend usage, fixtures, example requests | Ready for Ayaan |
