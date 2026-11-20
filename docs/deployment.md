# Deployment plan

**Status:** written, **not deployed yet** (Saad, 18 Nov: "write how we will be deploying as we are not deploying right away"). Everything below has been prepared in the repo so that deploying is a configuration exercise, not a coding one. The local Docker stack (§8) is the demo fallback and works today.

Stack decision: D-031 (ADR-001) — Next.js on **Vercel**, FastAPI on **Render**, Postgres + object storage on **Supabase**. All on free tiers.

---

## 1. Target architecture

```
                    HTTPS                         HTTPS (server-side rewrite /api/*)
 Browser  ─────────────────►  Vercel: Next.js  ─────────────────────────────────►  Render: FastAPI (Docker)
 (any role)                   apps/web                                             apps/api
                                                                                    │  ├─ Postgres  ─► Supabase transaction pooler :6543
                                                                                    │  └─ S3 API    ─► Supabase Storage (private bucket)
 Site laptop                                                                        │
 ├─ Chrome: https://<vercel>/station  ──(camera frames, http://localhost:8200)──►  CV station (local, services/cv-station)
 └─ CV station  ── HTTPS + X-API-Key ────────────────────────────────────────────►  Render /api/v1/integrations/cv/*
 cron-job.org  ── HTTPS + X-Job-Token ───────────────────────────────────────────►  Render /api/v1/internal/jobs/*
```

- The browser only ever talks to the Vercel origin; `/api/*` is proxied, so the refresh-token cookie is first-party (`SameSite=Lax`, `HttpOnly`, `Secure`, path `/api/v1/auth`).
- The **CV station stays on the site laptop** (face model `buffalo_l` is licensed for non-commercial research only and needs the webcam). It calls the hosted API with its device key; the `/station` page served by Vercel talks to it on `http://localhost:8200` (browsers allow `localhost` from HTTPS pages; the station answers the Private-Network-Access preflight).
- Background jobs (CV end-of-day close, notification scans, snapshot purge) run inside the API every 15 min **and** are exposed as cron endpoints, because the free Render instance sleeps (§6).

## 2. Accounts and cost

| Service | Plan | Used for | Account owner |
|---|---|---|---|
| Supabase | Free | Postgres 16, Storage (S3-compatible) | team account |
| Render | Free web service | API container | team account |
| Vercel | Hobby | Web app | team account |
| cron-job.org | Free | job triggers + keep-warm | team account |
| GitHub | Free | repo, CI | already used |

Free tiers are fine for an FYP demo (non-commercial). Limits are in §6 — **re-check them on the day of deployment**, they change.

## 3. One-time setup, in order

### 3.1 Generate secrets (on any machine)

```bash
python3 -c "import secrets; [print(n, secrets.token_urlsafe(48)) for n in ('JWT_SECRET','API_KEY_PEPPER','INTERNAL_JOBS_SECRET')]"
```

Keep them in the team password manager. Never commit them; never paste them in chat. Changing `API_KEY_PEPPER` later invalidates every CV device key; changing `JWT_SECRET` logs everyone out.

### 3.2 Supabase (database + storage)

1. New project → region **closest to Render's region** (pick the same continent; e.g. Mumbai/Singapore). Save the DB password.
2. **Database → Extensions:** nothing to do — migration `0001` runs `CREATE EXTENSION IF NOT EXISTS pgcrypto, citext, btree_gist` (all allowed on Supabase).
3. **Connection strings** (Project Settings → Database):
   - `DATABASE_URL` = **Transaction pooler** (port **6543**). The API detects `:6543/` and turns off psycopg prepared statements, which PgBouncer transaction mode cannot keep.
   - `DATABASE_URL_DIRECT` = **Session pooler** (port 5432) — used only by Alembic migrations. (The "direct connection" host is IPv6-only on the free plan and Render has no IPv6 egress, so use the session pooler.)
   - Both may start with `postgres://` — the API rewrites that to `postgresql+psycopg://`.
4. **Storage:** create bucket `imarah`, **private** (never public; the API hands out 5-minute presigned URLs).
5. **Storage → S3 connection:** enable, create an access key pair. Note the endpoint `https://<project-ref>.supabase.co/storage/v1/s3` and region.

### 3.3 Render (API)

1. New → **Web Service** → connect the GitHub repo.
2. Runtime **Docker**, **Root directory** `apps/api`, Dockerfile `apps/api/Dockerfile`. Instance: Free. Region: same as Supabase.
3. **Health check path:** `/healthz` (`/readyz` also pings the DB).
4. Start command: leave the Dockerfile `CMD` — it runs `alembic upgrade head` then uvicorn on `$PORT`. (Render's separate pre-deploy command is a paid feature; running migrations at start is safe because Alembic takes a lock and migrations are idempotent.)
5. Environment variables — see §4.1. A reference blueprint is in `infra/render.yaml` (values marked `sync: false` are entered in the dashboard).
6. Deploy. Check the logs show `Running upgrade … -> 0006` on the first boot, then JSON request logs.

### 3.4 Vercel (web)

1. New Project → import the repo → **Root directory** `apps/web` → framework preset **Next.js**.
2. Environment variables (§4.2): `API_URL=https://<render-service>.onrender.com`, `NEXT_PUBLIC_CV_STATION_URL=http://localhost:8200`.
3. Deploy. Open `https://<project>.vercel.app/login` and try a wrong password: "Invalid email or password" proves the `/api` proxy reaches Render (a network error means `API_URL` is wrong or Render is still waking up).

### 3.5 Seed the hosted database (from a laptop)

The seed drives the API in-process, so run it locally with the hosted settings:

```bash
cd apps/api
export ENVIRONMENT=production COOKIE_SECURE=true \
  DATABASE_URL='<transaction pooler url>' DATABASE_URL_DIRECT='<session pooler url>' \
  JWT_SECRET=… API_KEY_PEPPER=… INTERNAL_JOBS_SECRET=… \
  S3_ENDPOINT_URL='https://<ref>.supabase.co/storage/v1/s3' S3_PUBLIC_ENDPOINT_URL='https://<ref>.supabase.co/storage/v1/s3' \
  S3_REGION=<region> S3_BUCKET=imarah S3_ACCESS_KEY=… S3_SECRET_KEY=…
.venv/bin/python -m scripts.seed_demo
```

It prints the six demo logins and the **CV device key for Tower A** (shown once — put it in the laptop's `services/cv-station/.env`). Use the **same** `API_KEY_PEPPER` as Render or the key will not validate. Then take a backup (§7).

Optional: `python -m scripts.create_superadmin` (platform super admin, no UI).

### 3.6 Cron jobs (cron-job.org)

All `POST`, header `X-Job-Token: <INTERNAL_JOBS_SECRET>`, base `https://<render-service>.onrender.com/api/v1/internal/jobs`:

| Job | Path | Schedule (Asia/Karachi) |
|---|---|---|
| CV end-of-day close (BR-ATT-5) | `/attendance-close-day/run` | every 30 min |
| Notification scans (NTF-01) | `/notifications-scan/run` | every 30 min |
| Snapshot retention (NFR-05) | `/snapshot-retention/run` | daily 03:00 |
| Keep-warm (demo day only) | `GET https://<render>/readyz` | every 10 min, 2 h before the demo |

All four are idempotent (dedupe keys / closed-day markers), so overlapping runs are harmless. `/readyz` also touches the database, which counts as activity for Supabase's inactivity pause.

### 3.7 Site laptop (CV station)

1. `make station-setup` (once; downloads Ayaan's code + `buffalo_l`, ~275 MB).
2. `services/cv-station/.env`:
   ```
   IMARAH_BACKEND_URL=https://<render-service>.onrender.com/api/v1/integrations/cv
   IMARAH_CV_API_KEY=<key from the seed or Settings → CV devices>
   ALLOWED_ORIGINS=https://<project>.vercel.app,http://localhost:3000
   ```
3. Workers on Tower A need a clear face photo and biometric consent; the station syncs every 5 min (or press *Sync* on the station page).
4. `make station`, open `https://<project>.vercel.app/station` in Chrome on the laptop, allow the camera.
5. Optional PPE demo data: `make dummy-ppe n=5` (labelled DUMMY until Ayaan's PPE model is integrated).

### 3.8 Smoke test (every role)

| Role | Login | Check |
|---|---|---|
| Org admin | admin@… | dashboard tiles + cost chart; project summary PDF has the logo; bell shows alerts |
| Site manager | sm1@… | mark today's attendance on Tower A from a phone (360 px); save a daily report |
| Contractor | ct1@… | sees only own crew and contracts; ledger CSV downloads |
| Viewer | vw@… | no money anywhere; attendance report shows totals only |
| Station | laptop | check-in appears on the sheet within ~10 s (NFR-07) |

## 4. Environment variables

### 4.1 API (Render)

| Variable | Value | Notes |
|---|---|---|
| `ENVIRONMENT` | `production` | turns on HSTS, hides SQL parameters in logs, disables `/docs` + OpenAPI, and **refuses to start** with default secrets or `COOKIE_SECURE=false` |
| `LOG_LEVEL` | `INFO` | JSON logs with request id |
| `DATABASE_URL` | Supabase transaction pooler (:6543) | |
| `DATABASE_URL_DIRECT` | Supabase session pooler (:5432) | migrations only |
| `JWT_SECRET` | 48+ random bytes | ≥ 32 bytes enforced |
| `API_KEY_PEPPER` | random | CV key hashing |
| `INTERNAL_JOBS_SECRET` | random | cron header |
| `COOKIE_SECURE` | `true` | |
| `S3_ENDPOINT_URL` / `S3_PUBLIC_ENDPOINT_URL` | `https://<ref>.supabase.co/storage/v1/s3` | same value hosted |
| `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` | from Supabase | bucket `imarah`, private |
| `BACKGROUND_JOBS_INTERVAL_MINUTES` | `15` | in-process loop while awake; cron covers sleep |
| `RATE_LIMIT_ENABLED` | `true` | in-process limiter (one instance) |
| `CORS_ORIGINS` | *(unset)* | not needed: the web app proxies `/api` |
| `PORT` | set by Render | |

### 4.2 Web (Vercel)

| Variable | Value |
|---|---|
| `API_URL` | `https://<render-service>.onrender.com` (no trailing slash) |
| `NEXT_PUBLIC_CV_STATION_URL` | `http://localhost:8200` (baked in at build time) |

### 4.3 CV station (laptop) — see §3.7.

## 5. Production security checklist

- [ ] `ENVIRONMENT=production` (startup guard checks secrets + secure cookie).
- [ ] Secrets only in Render/Vercel dashboards and the password manager.
- [ ] Bucket private; presigned URLs expire after 5 min.
- [ ] Supabase: the API connects as the project's `postgres` role; do **not** expose Supabase's auto REST API with that data — in Supabase → API settings, remove `public` from exposed schemas (our tables have no RLS policies because only the API reads them).
- [ ] Rate limits on login (30 / 5 min per IP, 10 / 5 min per email), signup, refresh, password change, CV (failed keys 30 / 5 min per IP; 600 req/min per device).
- [ ] `/docs` returns 404 in production.
- [ ] Response headers: HSTS, `nosniff`, `X-Frame-Options: DENY`, CSP `frame-ancestors 'none'`, `Cache-Control: no-store` on `/api`.
- [ ] Rotate the seeded demo passwords if the URL is shared outside the jury.

## 6. Free-tier limits and how we live with them

Values as known on 18 Nov 2026 — **verify on the provider pages before deploying**.

| Limit | Effect | Mitigation |
|---|---|---|
| Render free instance **sleeps after ~15 min idle**; cold start ≈ 1 min | first request after idle is slow; in-process jobs pause | keep-warm cron on demo day; jobs are also cron endpoints; every job catches up (CV close looks back 7 days) |
| Render free: 512 MB RAM, shared CPU | PDF rendering (WeasyPrint) is the heaviest call | measured locally < 1 s for R9; fine at demo scale |
| Supabase free project **pauses after ~1 week without activity** | site down until resumed from the dashboard | `/readyz` cron touches the DB; resume manually if paused |
| Supabase free: ~500 MB database, ~1 GB storage | ample for demo; snapshots are the only growth | snapshot purge (90 days, per-org setting) |
| Vercel Hobby: non-commercial use | OK for the FYP | move to Pro if Imarah.Tech is ever commercial |
| Vercel proxy request body size | large uploads through `/api` rewrite could be rejected | images are ≤ 5 MB and documents ≤ 10 MB by our own limits; **test a 5 MB photo upload after deploying**; fallback: point uploads at the Render URL with CORS |
| In-process rate limiter | per instance | fine for one instance; use Redis if scaled out |

## 7. Backups and restore

- **Database:** `DATABASE_URL='<session pooler url>' make backup` → `backups/imarah-<timestamp>.dump` (git-ignored). Take one right after seeding and one the evening before the demo.
- **Restore** (into an empty DB only — the script refuses otherwise): `DATABASE_URL=… make restore f=backups/<file>.dump`.
- **Files** (photos, PDFs, snapshots) live in the bucket, not in the dump. Copy them with any S3 client using the Supabase S3 keys, e.g.
  `aws s3 sync s3://imarah ./backups/bucket --endpoint-url https://<ref>.supabase.co/storage/v1/s3`.
- The seed is reproducible (`make seed-demo`), so a fresh demo dataset is always 2 minutes away.

## 8. Local fallback (works today, no internet needed except the first image build)

```bash
make demo-up            # docker compose --profile full: postgres, storage, api (:8000), web (:3000)
docker compose exec api python -m scripts.seed_demo
open http://localhost:3000
make station            # on the same laptop, for face attendance
make demo-down          # stop (data kept in volumes)
```

Stop the dev servers first (`make api` / `make web` use the same ports). The compose API uses `apps/api/.env.example` (local secrets, `COOKIE_SECURE=false`) — fine for an offline demo, never for hosting.

## 9. Updating after go-live

- Push to `main` → CI (lint, types, tests with an 80 % coverage gate, web build) → Render and Vercel auto-deploy from `main`.
- Schema changes ship as Alembic migrations; they run on the next API start. Take a backup first.
- Roll back: Render and Vercel both keep previous deploys ("Rollback" button). A migration that must be undone needs `alembic downgrade -1` from a laptop with `DATABASE_URL_DIRECT`.
