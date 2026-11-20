# Progress — Imarah.Tech

_Last updated: 20 Nov 2026_ · Detail per phase: [docs/phases](docs/phases/README.md) · Decisions: [docs/decisions/decision-log.md](docs/decisions/decision-log.md)

## Where we are

**Module 2 — Construction Site Management is feature-complete for the FYP-I demo.** All nine build phases are done,
tested and merged; the three camera models (face attendance, safety gear, materials) run on a laptop and feed the app.
Nothing is hosted yet — it runs locally (`README.md`).

| # | Phase | State | What it delivered |
|---|---|---|---|
| 0 | Foundation | ✅ | Monorepo, auth (JWT + refresh cookie), organisations, roles, multi-tenancy, app shell, CI |
| 1 | Projects & workforce | ✅ | Projects, members, contractors, contracts, workers, wage history, assignments, photos |
| 2 | Attendance & payroll | ✅ | Daily attendance sheet, pay runs, advances, deductions, payslip PDFs |
| 3 | Materials & insurance | ✅ | Catalogue, suppliers, stock ledger, plans, low stock; insurance policies |
| 4 | Progress, DPR & safety | ✅ | Milestones/tasks/progress, daily reports, violations, incidents |
| 5 | CV integration | ✅ | CV contract, devices + keys, face-attendance station (Ayaan's model), end-of-day close |
| 6 | Dashboards, reports, notifications | ✅ | Role dashboards, project overview, reports R1–R9 (PDF/CSV), notification scans |
| 7 | Hardening & demo | ✅ (hosting deferred) | Rate limits, security headers, retention, backups, demo seed, deployment plan |
| 8 | Site monitoring | ✅ | One repo (`ml/`), safety-gear + materials cameras (Hadi's models), suggested consumptions |
| — | Brand + landing page | ✅ | imarah.tech palette and fonts (News Cycle / Inter) across the app, public landing page at `/` |

**Quality today:** 146 API tests (coverage gate 80 %, last measured ~92 %), 10 station tests, 77 face-attendance
tests, Hadi's logic tests, 13 web tests; lint and type checks clean; 200-worker attendance sheet loads in 0.1 s.

**Camera models on this laptop (CPU):** face attendance real-time; safety gear ~0.15 s a frame; materials ~5–6 s a frame
(accurate) or ~0.3 s (fast); all three loaded ≈ 2.3 GB RAM.

## What to do next

### Now (before the FYP-I demo)

- [ ] **GitHub:** invite Ayaan and Hadi as collaborators; put Saad's GitHub name in `.github/CODEOWNERS`; turn on
      branch protection for `main` (PR + green CI).
- [ ] **Hadi:** remove the project proposal PDF from his public `FYP-I` repo (personal data). Ayaan and Hadi now work in
      `ml/` of this repo (see `CONTRIBUTING.md`).
- [ ] **Browser pass:** every site-manager screen at 360 px width, light and dark mode (Phase 7 checklist).
- [ ] **Rehearse the demo twice** with [docs/demo-script.md](docs/demo-script.md); upload the presenter's face photo;
      bring a helmet and a few cement bags (or sacks) for the live camera parts.
- [ ] **Decide hosting:** follow [docs/deployment.md](docs/deployment.md) (Vercel + Render + Supabase) or demo locally
      with `make demo-up` as the fallback.

### Soon

- [ ] **Calibrate on real site footage:** face thresholds (match 0.45 / unknown 0.25), the PPE "too far" size, the
      materials look-alike threshold — all are placeholders from small photo sets.
- [ ] **Safety model gaps:** hi-vis jackets missed as vests, cut-off heads read as "no helmet"; boots/gloves/harness not
      detectable yet (Hadi).
- [ ] **Liveness check** for face attendance (a printed photo can fool it today; events already carry a `liveness` field).
- [ ] **Fixed site cameras:** read RTSP/IP cameras in the station, one role + project per camera, instead of the browser.
- [ ] **Module 1 (building health assessment):** bring the crack-detection + VLM report module into this repo and onto
      the same platform (accounts, organisations, app shell).

### Later (FYP-II)

- [ ] Module 3 — building monitoring (IoT sensors + weather).
- [ ] Module 4 — urbanisation analysis (satellite / geospatial).
- [ ] Nice-to-haves left from Module 2: worker CSV import, attendance month grid, purchase orders, offline mode for the
      web app (the camera station already queues events offline).

## Known limitations

- Payroll records salaries only; no payments are made (by design, from the proposal).
- The web app needs a connection; only the camera station works offline.
- Camera accuracy figures come from small public photo sets, not our own site footage.
- Model licences: InsightFace `buffalo_l` is non-commercial research only; YOLO weights and Ultralytics are AGPL-3.0.
