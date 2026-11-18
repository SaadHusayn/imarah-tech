# 05 — API Contract (v1)

| | |
|---|---|
| **Status** | Draft v0.1 — endpoint catalogue. Exact request/response schemas live in code (Pydantic) and the generated OpenAPI at `/api/v1/openapi.json` (`/docs` UI). |
| **CV endpoints** | Fully specified in `cv-spec-for-ayaan.md §6` (source of truth). |

---

## 1. Conventions

| Item | Rule |
|---|---|
| Base | `/api/v1` (browser reaches it via Next.js same-origin rewrite) |
| Auth | `Authorization: Bearer <access JWT>`; refresh via httpOnly cookie on `/api/v1/auth/*`. CV: `X-API-Key`. |
| Content | JSON; uploads `multipart/form-data`; PDFs `application/pdf`; CSV `text/csv` |
| IDs | UUID |
| Dates | `YYYY-MM-DD` (org-local calendar day); timestamps ISO-8601 UTC |
| Money / qty | decimal **strings** (`"25000.00"`, `"12.500"`) |
| List | `?page=1&page_size=25&sort=-created_at&q=search&<filters>` → `{ "items": [], "total": 0, "page": 1, "page_size": 25 }` (max 100) |
| Archive | `DELETE` = archive (soft) unless noted; `?include_archived=true` on lists (OA) |
| Errors | `{ "error": { "code": "STRING_CODE", "message": "...", "details": {} } }` |
| Status codes | 200, 201, 204, 400 (domain rule), 401, 403 (role), 404 (not found **or** out of scope/tenant), 409 (conflict/duplicate/locked), 422 (validation), 429 |

**Domain error codes (examples):** `ATTENDANCE_LOCKED`, `ASSIGNMENT_OVERLAP`, `NOT_ASSIGNED_ON_DATE`, `FUTURE_DATE`, `STOCK_NEGATIVE`, `PAYROLL_OVERLAP`, `PAYROLL_NET_NEGATIVE`, `RUN_NOT_EDITABLE`, `MILESTONE_WEIGHTS_INVALID`, `DPR_LOCKED`, `CONTRACT_REQUIRED`, `PASSWORD_CHANGE_REQUIRED`, `INVALID_CREDENTIALS`.

Role codes: **OA** org admin · **SM** site manager · **CT** contractor · **VW** viewer · "scoped" = limited by project membership / ownership (see `02-requirements.md §3`).

---

## 2. Endpoints

### 2.1 Auth & me
| Method | Path | Who | Notes |
|---|---|---|---|
| POST | `/auth/signup` | public | Create org + OA; returns tokens |
| POST | `/auth/login` | public | Rate limited |
| POST | `/auth/refresh` | cookie | Rotates refresh token |
| POST | `/auth/logout` | any | |
| POST | `/auth/change-password` | any | Clears `must_change_password` |
| GET | `/me` | any | User, role, org summary, project ids, contractor id |
| PATCH | `/me/preferences` | any | theme |

### 2.2 Organization & users
| Method | Path | Who | Notes |
|---|---|---|---|
| GET / PATCH | `/org` | OA (GET: all) | Name, timezone, settings |
| POST | `/org/logo` | OA | multipart |
| GET / POST | `/users` | OA | Create returns temp password once |
| GET / PATCH | `/users/{id}` | OA | role, active, projects |
| POST | `/users/{id}/reset-password` | OA | New temp password |

### 2.3 Projects, members, structure
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/projects` | all (scoped) | filters: status, q |
| POST | `/projects` | OA | |
| GET / PATCH / DELETE | `/projects/{pid}` | GET scoped; write OA | |
| GET | `/projects/{pid}/overview` | scoped | Dashboard numbers (DSH-02) |
| GET / PUT | `/projects/{pid}/members` | OA | PUT replaces SM/VW list |
| GET / PUT | `/projects/{pid}/ppe-requirements` | GET scoped; PUT OA, SM | |
| GET / POST | `/projects/{pid}/milestones` | GET scoped; POST OA, SM | |
| PATCH / DELETE | `/milestones/{id}` | OA, SM | |
| GET / POST | `/projects/{pid}/tasks` | GET scoped; POST OA, SM | filters: milestone, contract, status, overdue |
| GET / PATCH / DELETE | `/tasks/{id}` | GET scoped; write OA, SM | |

### 2.4 Contractors, contracts, payments
| Method | Path | Who | Notes |
|---|---|---|---|
| GET / POST | `/contractors` | GET OA, SM (CT → own); POST OA, SM | |
| GET / PATCH / DELETE | `/contractors/{id}` | OA, SM; CT GET own | |
| POST | `/contractors/{id}/login` | OA | Creates CT user, returns temp password |
| GET / POST | `/contracts` | GET scoped; POST OA, SM | filters: project, contractor, status |
| GET / PATCH / DELETE | `/contracts/{id}` | GET scoped; write OA, SM | includes paid + balance |
| GET / POST | `/contracts/{id}/payments` | GET scoped; POST **OA** | |
| DELETE | `/contractor-payments/{id}` | OA | archive |

### 2.5 Workers
| Method | Path | Who | Notes |
|---|---|---|---|
| GET / POST | `/workers` | OA, SM, CT (own); VW GET limited fields | filters: project, contractor, trade, status, assigned_on |
| GET / PATCH / DELETE | `/workers/{id}` | scoped | |
| POST | `/workers/{id}/photo` | OA, SM, CT (own) | multipart; sets photo_updated_at |
| GET / POST | `/workers/{id}/wage-rates` | OA, SM, CT (own) | |
| GET / POST | `/workers/{id}/assignments` | OA, SM, CT (own, contracted projects) | |
| PATCH | `/assignments/{id}` | same | end an assignment |
| GET | `/workers/{id}/summary` | scoped | attendance, payroll, insurance, violations |

### 2.6 Attendance
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/projects/{pid}/attendance/{date}` | scoped | Sheet: assigned workers + existing records + lock state + flags; filter contractor |
| PUT | `/projects/{pid}/attendance/{date}` | OA, SM | Bulk upsert whole day; 409 `ATTENDANCE_LOCKED` |
| GET | `/projects/{pid}/attendance` | scoped | Range query `?from&to&worker_id` (R1 data) |
| GET | `/projects/{pid}/attendance/{date}/sightings` | OA, SM | CV sightings for review |

### 2.7 Payroll
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/projects/{pid}/payroll-runs` | scoped | |
| POST | `/projects/{pid}/payroll-runs` | OA, SM (direct); CT (own) | body: period_start, scope → generates draft |
| GET / DELETE | `/payroll-runs/{id}` | scoped; DELETE draft only | lines included |
| POST | `/payroll-runs/{id}/regenerate` | owner | draft/review only |
| POST | `/payroll-runs/{id}/submit-review` | owner | draft → review |
| POST | `/payroll-runs/{id}/finalize` | OA, SM, CT (own) | locks run + attendance |
| POST | `/payroll-lines/{id}/items` | owner | bonus/allowance/deduction |
| DELETE | `/payroll-line-items/{id}` | owner | draft/review only |
| POST | `/payroll-lines/{id}/mark-paid` | owner | date, method, reference |
| GET / POST | `/workers/{id}/advances` | owner | |
| GET | `/payroll-lines/{id}/payslip.pdf` | scoped | R3 |
| GET | `/payroll-runs/{id}/export.csv` | scoped | R2 |

### 2.8 Insurance
| Method | Path | Who | Notes |
|---|---|---|---|
| GET / POST | `/insurance-policies` | scoped (VW: project policies only) | filters: scope, project, worker, status |
| GET / PATCH / DELETE | `/insurance-policies/{id}` | scoped | |
| POST | `/insurance-policies/{id}/document` | writer | multipart |
| PUT | `/insurance-policies/{id}/workers` | OA, SM | group coverage list |
| GET | `/projects/{pid}/uninsured-workers` | OA, SM | |

### 2.9 Materials
| Method | Path | Who | Notes |
|---|---|---|---|
| GET / POST | `/materials` | GET all; POST OA, SM | |
| PATCH / DELETE | `/materials/{id}` | OA, SM | |
| GET / POST | `/suppliers` | GET OA, SM; POST OA, SM | |
| PATCH / DELETE | `/suppliers/{id}` | OA, SM | |
| GET | `/projects/{pid}/stock` | scoped | balance, planned, variance, low-stock flag, cost |
| PUT | `/projects/{pid}/material-plans` | OA, SM | planned qty + reorder level |
| GET / POST | `/projects/{pid}/material-transactions` | GET scoped; POST OA, SM | transfer creates pair; 409 `STOCK_NEGATIVE` |

### 2.10 Progress & DPR
| Method | Path | Who | Notes |
|---|---|---|---|
| GET / POST | `/tasks/{id}/progress-updates` | GET scoped; POST OA, SM | returns warning flag if contradicts later update |
| GET | `/projects/{pid}/progress` | scoped | rollup tree + on-track + overdue |
| GET | `/projects/{pid}/daily-reports` | scoped | `?from&to`; includes missing dates |
| GET | `/projects/{pid}/daily-reports/{date}` | scoped | existing or prefilled draft (auto manpower/materials) |
| PUT | `/projects/{pid}/daily-reports/{date}` | OA, SM | save draft |
| POST | `/daily-reports/{id}/submit` | OA, SM | locks |
| POST | `/daily-reports/{id}/reopen` | OA | reason required |
| POST | `/daily-reports/{id}/photos` | OA, SM | multipart |

### 2.11 Safety
| Method | Path | Who | Notes |
|---|---|---|---|
| GET / POST | `/projects/{pid}/violations` | GET scoped; POST OA, SM (manual) | filters: status, type, worker, contractor, source, from/to, anonymous |
| GET / PATCH | `/violations/{id}` | GET scoped; PATCH OA, SM | status, tag worker, note |
| GET / POST | `/projects/{pid}/incidents` | GET scoped; POST OA, SM | |
| GET / PATCH | `/incidents/{id}` | scoped; PATCH OA, SM | |
| POST | `/incidents/{id}/photos` | OA, SM | |
| GET | `/projects/{pid}/safety-summary` | scoped | compliance %, by type/contractor, repeat offenders, days since incident |

### 2.12 Dashboard, reports, notifications, files
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/dashboard` | all | role-specific payload (DSH-01/03) |
| GET | `/projects/{pid}/overview` | scoped | DSH-02 (attendance today, progress, safety, low stock, expiring insurance, cost, trends) |
| GET | `/reports/attendance` | scoped | R1 `?project_id&from&to&contractor_id&format=json\|csv` (≤ 62 days; viewer = daily totals only) |
| GET | `/reports/payroll/{run_id}` | scoped | R2 `?format=json\|csv\|pdf` |
| GET | `/reports/contractor-ledger` | OA, SM, CT | R4 `?contractor_id&project_id&format=json\|csv` |
| GET | `/reports/materials` | OA, SM, VW | R5 `?project_id&from&to&format=json\|csv` |
| GET | `/reports/progress` | scoped | R6 `?project_id&from&to&format=json\|pdf` |
| GET | `/reports/safety` | scoped | R7 `?project_id&from&to&format=json\|csv` |
| GET | `/reports/insurance` | OA, SM | R8 `?project_id&status&format=json\|csv` |
| GET | `/reports/project-summary/{pid}` | OA, SM | R9 `?format=json\|pdf` |
| GET | `/notifications` | own | `?unread=true` |
| GET | `/notifications/unread-count` | own | bell, polled every 60 s |
| POST | `/notifications/{id}/read`, `/notifications/read-all` | own | |
| POST | `/internal/jobs/notifications-scan/run` | `X-Job-Token` | runs all scans (idempotent); for external cron |
| GET | `/files/{id}/url` | scoped by owning entity | presigned URL (5 min) |

### 2.13 CV device management (user-facing)
| Method | Path | Who | Notes |
|---|---|---|---|
| GET / POST | `/cv-devices` | OA (GET: SM) | POST returns API key **once** |
| PATCH | `/cv-devices/{id}` | OA | name, projects, active |
| POST | `/cv-devices/{id}/rotate-key` | OA | new key once |
| GET | `/projects/{pid}/cameras` | scoped | status from heartbeats |

### 2.14 CV integration (machine) — see `cv-spec-for-ayaan.md §6`
| Method | Path |
|---|---|
| GET | `/integrations/cv/config` |
| POST | `/integrations/cv/heartbeat` |
| GET | `/integrations/cv/projects/{pid}/workers?updated_since=` |
| GET | `/integrations/cv/workers/{id}/photo` |
| POST | `/integrations/cv/attendance-events` |
| POST | `/integrations/cv/safety-events` |

### 2.15 Ops
| Method | Path | Who |
|---|---|---|
| GET | `/healthz`, `/readyz` | public |
| POST | `/internal/jobs/{name}/run?date=` | `X-Internal-Secret` |
