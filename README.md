# Imarah.Tech

**Smart building ecosystem** — final year project, BS Computer Science, FAST NUCES Karachi (2026–27).
Supervisor: Dr. Farrukh Shahid · Team: Saad Hussain, Hadi Abbas, Ayaan Moeen.

This repository holds **Module 2 — Construction Site Management**, which is also the platform base
(accounts, companies, app shell) the other modules plug into, and the team's computer-vision models.

> Current status and what comes next: **[progress.md](progress.md)**.

---

## Contents

1. [What it does](#what-it-does)
2. [How it is built](#how-it-is-built)
3. [Repository layout](#repository-layout)
4. [Set up (first time)](#set-up-first-time)
5. [Run it (every day)](#run-it-every-day)
6. [Try it](#try-it) — demo data, logins, workflows
7. [Cameras: attendance, safety gear, materials](#cameras-attendance-safety-gear-materials)
8. [Tests and checks](#tests-and-checks)
9. [Configuration](#configuration)
10. [Deployment](#deployment)
11. [Documentation](#documentation)
12. [Team and contributing](#team-and-contributing)
13. [Licences](#licences)

---

## What it does

Construction companies still run sites on paper registers, spreadsheets and phone calls. Module 2 puts the whole
site office in one web app (installable on a phone as a PWA), for many companies at once — each company sees only
its own data.

| Area | What you can do |
|---|---|
| **Projects** | Projects with budget, dates, members, required safety gear; overview with progress vs plan and cost vs budget |
| **Workers & contractors** | Worker profiles (CNIC, trade, wage history, photo, biometric consent), project assignments; contractor firms, contracts, payments, ledger |
| **Attendance** | Daily sheet per project; marked by the site manager or filled by the face-recognition station; flags (missing exit, short hours); end-of-day close |
| **Payroll records** | Pay runs from attendance, overtime, advances, deductions; finalize, mark paid, payslip PDFs. Records only — no money moves |
| **Materials** | Catalogue, suppliers, receipts / consumption / transfers / returns / adjustments per site, balance and cost, plan vs actual, low stock; **camera-suggested consumptions** to confirm |
| **Insurance** | Project and worker policies, expiry warnings, uninsured workers |
| **Progress** | Milestones and tasks, progress updates with photos, progress vs straight-line plan; daily progress reports (DPR) prefilled from the day's records |
| **Safety** | Violations (from the safety camera or by hand), incidents, acknowledge → resolve, compliance |
| **Dashboards & reports** | Dashboard per role; reports R1–R9 (attendance, payroll, payslips, contractor ledger, stock, progress, project summary …) as PDF / CSV |
| **Notifications** | Low stock, expiring insurance, overdue tasks, missing DPRs, offline cameras, new violations, material suggestions |

**Roles:** organisation admin (everything, including money) · site manager (their projects' daily work) ·
contractor (own crew and contracts only) · viewer (progress and safety, no names, no money).

**Cameras** (run on the site laptop, results sent to the server):

| Page | Model (owner) | What happens |
|---|---|---|
| `/station/attendance` | InsightFace `buffalo_l` (Ayaan) | Worker looks at the camera → check-in / check-out on the attendance sheet |
| `/station/safety` | YOLOv8s PPE (Hadi) + face ID | Helmet / vest missing for 5 s → violation with snapshot (and name, if the face is known) |
| `/station/materials` | YOLO11s + OWLv2 + CLIP (Hadi) | Items in a drawn zone get numbers; items taken out → suggested consumption the site manager confirms |

### The wider project

| # | Module | State |
|---|---|---|
| 1 | Building health assessment — crack detection + VLM inspection report | In progress (separate repo, Hadi / Ayaan) |
| 2 | **Construction site management** — this repo | Working (Phases 0–8 done) |
| 3 | Building monitoring — IoT sensors + weather | FYP-II |
| 4 | Urbanisation analysis — satellite / geospatial | FYP-II |

---

## How it is built

```
 browser (Next.js PWA) ──/api──► FastAPI (modular monolith) ──► PostgreSQL 16
        │                               │                      S3 storage (RustFS locally, Supabase hosted)
        │ /station/* pages              │ in-process jobs: CV day close, notification scans, snapshot purge
        ▼                               ▲
 CV station on the site laptop :8200 ───┘  X-API-Key, contract v1.2 (docs/cv-spec-for-ayaan.md)
   ml/face-attendance  ml/site-monitoring
```

| Part | Stack |
|---|---|
| Web | Next.js 16 (App Router), TypeScript, Tailwind CSS 4, shadcn/ui (Base UI), TanStack Query, Recharts, `openapi-typescript` client |
| API | Python 3.12+, FastAPI, SQLAlchemy 2, Alembic, Pydantic 2, own JWT auth (access token + rotating refresh cookie), WeasyPrint PDFs |
| Data | PostgreSQL 16 (multi-tenant by `organization_id`), S3-compatible object storage |
| CV station | FastAPI, onnxruntime + InsightFace, PyTorch (CPU) + Ultralytics + Transformers, SQLite outboxes |
| Design | imarah.tech brand: palette slate / blue / ice / bone / bronze, **News Cycle** for headings, **Inter** for the interface; light + dark |

Key decisions are logged in [docs/decisions/decision-log.md](docs/decisions/decision-log.md) (D-001 … D-067).

---

## Repository layout

```
imarah-tech/
├── apps/
│   ├── api/                 FastAPI backend — app/modules/<area>/{models,schemas,service,router}.py, migrations/, tests/, scripts/
│   └── web/                 Next.js app — src/app (routes), src/features/<area>, src/components, src/lib
├── ml/
│   ├── face-attendance/     Ayaan — face recognition + entry/exit sessions
│   └── site-monitoring/     Hadi — safety gear + materials models (weights in models/)
├── services/
│   └── cv-station/          local station service that runs the ml/ models and talks to the API
├── docs/                    requirements, architecture, data model, API, decisions, phases, CV specs, demo script
├── infra/                   Postgres init, backup/restore scripts, Render blueprint
├── docker-compose.yml       Postgres + storage (and the full stack with --profile full)
├── Makefile                 every command below (make help)
├── progress.md              where the project stands, what is next
└── CONTRIBUTING.md          how the three of us work in this repo
```

---

## Set up (first time)

**You need:** Linux or macOS (Windows: use WSL2), **Docker** (your user in the `docker` group), **Python ≥ 3.12**,
**Node ≥ 22**, `make`, ~6 GB free disk (most of it for the camera models).

```bash
git clone https://github.com/SaadHusayn/imarah-tech.git
cd imarah-tech

make setup        # API venv + deps, web deps, copies apps/api/.env and apps/web/.env.local from the examples
make infra        # Postgres :5432 + RustFS S3 storage :9000 (console :9001) in Docker
make migrate      # create the database tables
```

The example env files work as they are for local use. For anything shared, change the secrets in `apps/api/.env`
(`JWT_SECRET`, `API_KEY_PEPPER`, `INTERNAL_JOBS_SECRET`) — see [Configuration](#configuration).

**Cameras (optional):**

```bash
make station-setup   # station venv: InsightFace + buffalo_l (~275 MB), CPU PyTorch, Ultralytics, Transformers
```

The materials models (OWLv2 + CLIP, ~1.2 GB) download from Hugging Face the first time the materials page is opened.

---

## Run it (every day)

Three terminals from the repo root:

```bash
make infra       # once per boot (containers keep their data)
make api         # terminal 1 — API on http://localhost:8000 (interactive docs at /docs)
make web         # terminal 2 — web app on http://localhost:3000
make station     # terminal 3 — only for the cameras, on http://localhost:8200
```

Open **http://localhost:3000** — the landing page. *Get started* registers a new company; *Log in* opens the app.

Stop: `Ctrl-C` in each terminal, then `make infra-down`.

---

## Try it

### Demo data

```bash
make seed-demo        # company "Demo Builders": 2 projects, 40 workers, 14 days of data, payroll, materials, safety
```

It prints the logins (password `ImarahDemo#2026` for all) and a **CV station key** for the Tower A project:

| Login | Role |
|---|---|
| `admin@demo-builders.pk` | Organisation admin |
| `sm1@demo-builders.pk` / `sm2@…` | Site managers (Tower A / Warehouse B) |
| `ct1@demo-builders.pk` / `ct2@…` | Contractors |
| `vw@demo-builders.pk` | Viewer |

Run it again with `make seed-demo suffix=2` for a second, separate copy. A guided 15-minute walk-through is in
[docs/demo-script.md](docs/demo-script.md).

### Your own company

1. `/signup` → company name, your name, email, password (you become the organisation admin).
2. **Projects → New project**; on the project's *Settings* tab set *Required safety gear* and the *Team on this project*.
3. **Workers → New worker** (tick *Biometric consent* if they will use face attendance), then **Assign** them to the project.
4. **Settings → Users** to invite site managers, contractors and viewers.
5. Daily work happens inside the project: *Attendance*, *Materials*, *Progress*, *Daily reports*, *Safety*, *Payroll*.

---

## Cameras: attendance, safety gear, materials

1. **Register the laptop:** Settings → **CV devices** → *Add device*, tick the project(s), copy the key (shown once).
2. **Give the station the key:**
   ```bash
   cp services/cv-station/.env.example services/cv-station/.env   # then paste the key into IMARAH_CV_API_KEY
   make station
   ```
3. Open one page at a time in Chrome on the laptop and allow the camera:

| Page | Setup before | Try |
|---|---|---|
| `/station/attendance` | Worker has *biometric consent*, a clear front-face **photo**, and is assigned to the project today. Press **Sync** | Choose ENTRY, look at the camera → "✓ Name — checked in"; later EXIT. Project → Attendance shows the **CV** row |
| `/station/safety` | Project → Settings → *Required safety gear*: tick **helmet** and/or **vest**, then press Sync | Stand in view without a helmet: amber countdown, after 5 s red → Project → Safety + bell |
| `/station/materials` | Materials → edit a material: **Camera label** (e.g. `cement bags`); record a delivery on the project | *Edit zones* → drag a box around the items, pick the material, Save. Take an item out → after ~2 scans a suggestion appears on Project → Materials → *Confirm* |

Notes: one face at a time at the gate; materials *Accurate* mode takes ~5–6 s a frame on a CPU (*Fast* ~0.3 s but misses
close-up bags); *Face attendance* on Project → Settings makes the end-of-day job mark absentees from the camera.
`make dummy-ppe n=5` sends fake safety violations when nobody can stand in front of the camera.
Details: [docs/cv-station.md](docs/cv-station.md), [docs/cv-site-monitoring.md](docs/cv-site-monitoring.md).

---

## Tests and checks

```bash
make lint     # ruff + mypy (API), eslint + tsc (web), ruff (station)
make test     # API pytest (146), web vitest, station pytest, Ayaan's and Hadi's model-logic tests
```

API tests need `make infra` running (they use a separate test database). CI (GitHub Actions) runs lint, API tests
with an 80 % coverage gate, web type-check/tests/build, station lint and Hadi's logic tests.

Other commands: `make migration m="…"` (new migration) · `make gen-api` (regenerate the web's API types) ·
`make backup` / `make restore f=…` · `make demo-up` (whole stack in Docker) · `make help`.

---

## Configuration

| File | Main settings |
|---|---|
| `apps/api/.env` | `DATABASE_URL`, `JWT_SECRET`, `API_KEY_PEPPER`, `INTERNAL_JOBS_SECRET`, `S3_*`, `COOKIE_SECURE`, `BACKGROUND_JOBS_INTERVAL_MINUTES`, `RATE_LIMIT_ENABLED` |
| `apps/web/.env.local` | `API_URL` (where the web server forwards `/api`), `NEXT_PUBLIC_CV_STATION_URL` (default `http://localhost:8200`) |
| `services/cv-station/.env` | `IMARAH_BACKEND_URL`, `IMARAH_CV_API_KEY`, `STATION_PROJECT_ID`, `CAMERA_ID`, `DET_SIZE`, `ALLOWED_ORIGINS` |

Never commit `.env` files. Organisation-level settings (working hours, overtime, recognition thresholds, snapshot
retention, logo) are edited in the app under **Settings**.

---

## Deployment

Not deployed yet. The plan — Vercel (web) + Render (API, Docker) + Supabase (Postgres + storage), env vars, cron jobs,
free-tier limits, backups — is in [docs/deployment.md](docs/deployment.md). The CV station always runs on the site
laptop. Offline fallback: `make demo-up`.

---

## Documentation

Start at [docs/README.md](docs/README.md): project context, requirements (`02`), architecture (`03`), data model (`04`),
API contract (`05`), decisions, the CV contract and station write-ups, deployment plan, demo script, and one file per
build phase in [docs/phases](docs/phases/README.md).

---

## Team and contributing

| | Role | Owns |
|---|---|---|
| Saad Hussain | Web app, backend, database, deployment | `apps/`, `services/`, `infra/`, `docs/` |
| Hadi Abbas | Computer vision — safety gear, materials, crack detection | `ml/site-monitoring/` |
| Ayaan Moeen | Face attendance, data, reports, IoT | `ml/face-attendance/` |

Branch → PR → CI green → review by the folder owner. Full rules in [CONTRIBUTING.md](CONTRIBUTING.md).

## Licences

Project code: © 2026–27 the Imarah.Tech team, all rights reserved (FYP). Third-party model weights keep their own terms:
InsightFace `buffalo_l` — non-commercial research only; Hadi's YOLO weights and Ultralytics — AGPL-3.0; OWLv2, CLIP —
Apache-2.0 / MIT. Check these before any commercial use.
