# 00 — Project Context (facts from proposal)

Source: `imarah-tech-final.pdf` (FYP proposal, 18 Sep 2026, FAST NUCES Karachi, BS CS/AI).

## Project

- **Name:** Imarah.Tech — smart building ecosystem (AI, CV, IoT, geospatial).
- **Delivery form:** single **Progressive Web App (PWA)** — web + mobile, one codebase.
- **Role-based dashboard** — "access designed differently for different user roles".
- **Timeline:** FYP-I Sep–Dec 2026, FYP-II Jan–May 2027.
- **Development style (proposal):** incremental, one module at a time; each module completed, integrated, tested before next.

## Team

| Member | Reg # | Primary role |
|---|---|---|
| Hadi Abbas | 23K-0927 | AI / CV models (defect, human detection, safety gear, analysis) |
| Saad Hussain | 23K-0705 | PWA: backend, database, UI, dashboards |
| Ayaan Moeen | 23I-0124 | Data prep, VLM reports, progress tracking & reporting, IoT, risk analysis |

## Modules

1. **Building Health Assessment** — image upload / camera capture → crack detection CV model → VLM inspection report.
2. **Construction Site Management** ← *our scope*
3. Building Monitoring (IoT + weather) — FYP-II.
4. Urbanization Analysis (satellite / geospatial) — FYP-II.

## Module 2 — what proposal says

> "The system will record and track information about workers, contractors, salaries, insurance, and material usage, and it will also support project progress tracking and report generation. Payroll functionality will only handle recording and tracking salary information; it won't handle actual financial transactions. Computer vision models will process visual input from the construction site to do automated attendance through human detection and to monitor whether required safety gear is being used."

Objective: "construction site management system that manages workers, contractors, payroll records, insurance information, and material usage, along with progress tracking and reporting."

Stakeholders named: real-estate developers, builders, contractors, **site managers** (track attendance, safety compliance, daily progress via dashboard), building control authorities (SBCA).

Problem statement (current state): attendance, contractor payments, insurance records, material tracking, progress reporting handled via paper registers, spreadsheets, informal communication.

### Feature areas

| Area | In proposal | Owner (proposal) |
|---|---|---|
| Workers | Yes | Saad |
| Contractors | Yes | Saad |
| Payroll (record-only, no real transactions) | Yes | Saad |
| Insurance records | Yes | Saad |
| Material usage | Yes | Saad |
| Progress tracking & reporting | Yes | Ayaan |
| CV attendance (human detection) | Yes | Hadi — **excluded from our scope** |
| CV safety gear detection | Yes | Hadi — **excluded from our scope** |

### Proposal timeline for Module 2 (tentative)

- Requirements + DB design: Dec 2026 (Saad)
- Workforce, payroll, material records: Jan–Feb 2027 (Saad)
- Progress tracking & reporting: Jan–Feb 2027 (Ayaan)
- Integration & testing: Feb–Mar 2027 (All)

## Our scope (stated by Saad, 10 Nov 2026)

- This semester team completes Module 1 **and** Module 2 (ahead of proposal timeline).
- Saad's task: Module 2 **backend + database + frontend + deployment**.
- **Excluded:** CV models for attendance and safety gear. (Integration hooks for them still need design — see questions.)

## Out of scope (proposal-wide)

- Actual financial transactions / payments.
