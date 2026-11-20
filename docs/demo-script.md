# Demo script — Module 2, Construction Site Management

**Length:** ~15 min + questions · **Data:** `make seed-demo` (org "Demo Builders") · **Password for all logins:** printed by the seed (`ImarahDemo#2026` by default)

| Who | Login | Shows |
|---|---|---|
| Org admin (Saima) | `admin@demo-builders.pk` | everything, money |
| Site manager, Tower A (Kamran) | `sm1@demo-builders.pk` | daily site work, on a phone |
| Contractor (Rana Construction) | `ct1@demo-builders.pk` | own crew + contracts only |
| Viewer (client rep) | `vw@demo-builders.pk` | progress + safety, no money |

## Before the jury arrives (30 min earlier)

1. Hosted: keep-warm cron on (deployment.md §3.6) and open the login page once. Local fallback: `make demo-up`.
2. Laptop: `make station`; open `/station/attendance` in Chrome, allow the camera; make sure the presenter's face photo is uploaded on one Tower A worker (biometric consent ticked) and the station shows "1+ faces". Open `/station/safety` and `/station/materials` once so their models are loaded (materials: wait until *Accurate* is ready). Put 2–3 cement bags (or bag-like sacks) on a table inside the *Cement store* zone.
3. Browser profiles/windows: admin (desktop), site manager (phone or DevTools 360 px), contractor, viewer.
4. Close other tabs; turn notifications off; zoom 110 %.

## Story (one working day on Tower A)

### 1. Morning overview — org admin (2 min)
- **Dashboard:** "two live projects, 24 of 40 workers on site, Rs 13.3 M spent of 75 M". Point at the tiles, the workers-on-site chart, cost vs budget bars.
- **Bell:** low stock, an expiring insurance policy, a missing daily report — "these come from scheduled scans, not typed by anyone".
- Click into **Tower A → Overview**: progress line vs plan (ahead of schedule), *Needs attention* list.

### 2. Attendance, two ways — site manager + station (3 min)
- **Station (laptop):** ENTRY mode, presenter looks at the camera → "✓ <name> — checked in 09:41". Mention: 3-frame confirmation, unknown faces rejected, one person at a time.
- **Phone, site manager:** Tower A → Attendance → today. The CV row shows the **CV badge + match score**. Mark two Warehouse workers manually (status, overtime) and save.
- Open a past day: **flags** (missing exit, short hours) sorted on top; *Scans* drawer shows every sighting. "Manual edits always win; finalized payroll locks the day."

### 3. Payroll — org admin (2 min)
- Tower A → Payroll: last week's run is **finalized**, two-thirds paid. Open a line → payslip **PDF**.
- Show the **draft** run on Warehouse B: totals from attendance, advance recovery as a deduction.
- Reports → **R2 Payroll summary PDF** (landscape, logo).

### 4. Materials — site manager (2.5 min)
- **Live, laptop:** `/station/materials` → bags in the *Cement store* zone get numbered boxes (#1, #2 …). Take one out of the zone: after two scans (~12 s) it turns red *used* and "1 × cement bags" is sent.
- Tower A → Materials: the **Materials camera** card asks to confirm the consumption (snapshot, suggested quantity) → *Confirm* → stock drops. "The camera never changes the ledger by itself." The seeded 4-bag suggestion is there too.
- Stock with **low-stock** badges; received vs consumed vs plan.
- Record a consumption against a task (e.g. 20 bags cement → *Slabs floors 1–3*). Balance updates; a receipt re-arms the low-stock alert.

### 5. Progress + daily report — site manager (2 min)
- Progress tab: update *Columns floors 4–6* to 30 % with a note.
- Daily reports: today's DPR is **prefilled** with manpower and materials from the day's records; add weather + an issue, submit (locks it; only the admin can reopen).

### 6. Safety — admin (2 min)
- **Live, laptop:** `/station/safety` → presenter stands in view without a helmet: box turns amber with a 5 s countdown, then red "NO HELMET – <name>" (face recognised). "Hi-vis jackets are often missed as a vest — known model limit."
- Safety tab: that violation appears with its real snapshot, next to the seeded camera ones (DEMO) and manual ones; compliance %.
- Tag an anonymous violation to a worker → contractor is filled automatically; acknowledge → resolve.
- Fallback without a person: `make dummy-ppe n=2` → new violations + bell notification within seconds.

### 7. Who sees what — contractor + viewer (1.5 min)
- **Contractor:** dashboard shows *My workers*, *Contract balance due Rs 3.9 M*, only own crew's violations; Reports → **R4 ledger CSV**.
- **Viewer:** progress and safety only; attendance report shows **daily totals, no names**; payroll/contracts are not in the menu.

### 8. Reports — admin (1 min)
- Reports page: pick **R9 Project summary** → preview → **PDF** (cost vs budget, progress chart, workforce, safety, materials, contracts).
- Mention the full set: R1–R9, CSV for spreadsheets, PDFs with the org logo.

### Close (30 s)
Multi-tenant (each company isolated, tested), role-scoped, audit log on sensitive changes, CV integrated through a versioned contract so Ayaan's models plug in without backend changes.

## Likely questions — short answers

| Question | Answer |
|---|---|
| What if the internet drops at site? | The station keeps events in a local outbox and sends them when back online; the web app is online-only in v1 (D-028). |
| Can a contractor inflate attendance? | No: contractors cannot mark attendance at all (D-013); CV or the site manager does. |
| Does the camera change stock on its own? | No. It suggests a consumption; the site manager confirms or dismisses it (D-062). |
| How fast are the models on a laptop? | Safety gear ~0.15 s a frame; materials ~5–6 s a frame in accurate mode, ~0.3 s in fast mode (CPU, no GPU). |
| Photo held up to the camera? | Liveness is not in Ayaan's model yet; events carry a liveness field and the backend can reject them once it exists. |
| Is face data stored? | Only on the site laptop (templates); the server stores the photo the admin uploaded, with consent; CV snapshots auto-delete after 90 days. |
| How is cost calculated? | Finalized direct payroll + contractor payments + materials received (D-054). |
| Scale? | 200-worker sheet loads in 0.1 s, saves in 0.3 s (test in repo). |

## Rehearsal log

| Date | Who | Duration | Problems → fix |
|---|---|---|---|
| | | | |
| | | | |
