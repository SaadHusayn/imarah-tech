# 04 — Data Model

| | |
|---|---|
| **Status** | Draft v0.1 (assumes recommended answers to `02-requirements.md §9` P1–P6) |
| **DB** | PostgreSQL 16 (extensions: `pgcrypto`, `btree_gist`, `citext`) |

---

## 1. Conventions

- **PK:** `id UUID DEFAULT gen_random_uuid()`.
- **Tenant column:** `organization_id UUID NOT NULL` on every tenant table (marked **[T]**), FK → `organizations`, indexed. Child tables of a tenant parent still carry it (simpler scoping + composite FKs later).
- **Audit mixin [A]:** `created_at timestamptz NOT NULL DEFAULT now()`, `created_by UUID NULL`, `updated_at timestamptz`, `updated_by UUID NULL`.
- **Archive mixin [S]:** `archived_at timestamptz NULL`, `archived_by UUID NULL` (soft delete; default queries exclude archived).
- **Money:** `NUMERIC(14,2)` PKR. **Quantities:** `NUMERIC(14,3)`. **Percent:** `NUMERIC(5,2)` 0–100.
- **Time:** `timestamptz` (UTC). **Calendar day:** `date` (interpreted in org timezone).
- **Enums:** Postgres `TEXT` + `CHECK` constraint (easier migrations than native enums), mirrored as Python `StrEnum`.
- **Names:** snake_case, plural tables.

---

## 2. ERD (core relationships)

```mermaid
erDiagram
    organizations ||--o{ users : has
    organizations ||--o{ projects : has
    organizations ||--o{ contractors : has
    organizations ||--o{ workers : employs
    organizations ||--o{ materials : catalogs
    organizations ||--o{ suppliers : has
    organizations ||--o{ cv_devices : registers

    users }o--o| contractors : "login for"
    users ||--o{ project_members : ""
    projects ||--o{ project_members : ""

    projects ||--o{ milestones : has
    milestones ||--o{ tasks : has
    contracts |o--o{ tasks : "covers"
    contractors ||--o{ contracts : signs
    projects ||--o{ contracts : has
    contracts ||--o{ contractor_payments : has

    contractors |o--o{ workers : supplies
    workers ||--o{ worker_wage_rates : has
    workers ||--o{ worker_assignments : has
    projects ||--o{ worker_assignments : has

    workers ||--o{ attendance_records : has
    projects ||--o{ attendance_records : has
    workers ||--o{ cv_sightings : "seen in"

    projects ||--o{ payroll_runs : has
    payroll_runs ||--o{ payroll_lines : has
    payroll_lines ||--o{ payroll_line_items : has
    workers ||--o{ worker_advances : has

    insurance_policies }o--o| workers : covers
    insurance_policies }o--o| projects : covers

    projects ||--o{ material_transactions : has
    materials ||--o{ material_transactions : of
    suppliers |o--o{ material_transactions : supplies
    projects ||--o{ project_material_stock : has

    tasks ||--o{ progress_updates : has
    projects ||--o{ daily_reports : has

    projects ||--o{ safety_violations : has
    workers |o--o{ safety_violations : "committed by"
    projects ||--o{ safety_incidents : has

    cv_devices ||--o{ cv_cameras : has
    cv_devices }o--o{ projects : "cv_device_projects"
```

---

## 3. Tables

### 3.1 Platform

**organizations** [A]
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| name | text NOT NULL | |
| logo_file_id | uuid NULL → files | |
| timezone | text NOT NULL DEFAULT 'Asia/Karachi' | |
| currency | char(3) NOT NULL DEFAULT 'PKR' | |
| settings | jsonb NOT NULL | Validated by Pydantic `OrgSettings`: pay_period (`weekly`/`monthly`), week_start (0–6, default 0=Mon), work_days (default Mon–Sat), shift_start ('08:00'), shift_end ('17:00'), break_minutes (60), ot_multiplier (1.5), full_day_hours (7), half_day_hours (3.5), insurance_expiry_days (30), snapshot_retention_days (90), cv defaults (match_threshold 0.80, confirm_seconds 5, cooldown_minutes 10, min_face_px 40, attendance_throttle_seconds 60) |

**users** [A][S]
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| organization_id | uuid NULL → organizations | NULL only for `super_admin` |
| email | citext NOT NULL **UNIQUE** | One user ↔ one org |
| password_hash | text NOT NULL | Argon2id |
| full_name | text NOT NULL | |
| phone | text NULL | |
| role | text NOT NULL | `super_admin`, `org_admin`, `site_manager`, `contractor`, `viewer` |
| contractor_id | uuid NULL → contractors | Required iff role = contractor (CHECK) |
| is_active | bool NOT NULL DEFAULT true | |
| must_change_password | bool NOT NULL DEFAULT true | |
| last_login_at | timestamptz NULL | |
| preferences | jsonb NOT NULL DEFAULT '{}' | theme, etc. |

**refresh_tokens**
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid NOT NULL → users | |
| family_id | uuid NOT NULL | Rotation chain |
| token_hash | text NOT NULL UNIQUE | SHA-256 |
| expires_at | timestamptz NOT NULL | |
| revoked_at | timestamptz NULL | |
| replaced_by | uuid NULL | |
| created_at, user_agent, ip | | |

**project_members** [T][A]
| Column | Type | Notes |
|---|---|---|
| project_id | uuid → projects | PK part |
| user_id | uuid → users | PK part; user role ∈ {site_manager, viewer} (service check) |

**files** [T]
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| storage_key | text NOT NULL UNIQUE | `org/{org}/{kind}/{yyyy}/{mm}/{uuid}.{ext}` |
| thumbnail_key | text NULL | images only |
| kind | text NOT NULL | `worker_photo`, `insurance_doc`, `material_photo`, `progress_photo`, `dpr_photo`, `incident_photo`, `cv_snapshot`, `cv_face_crop`, `org_logo` |
| original_name, mime_type | text | |
| size_bytes | bigint | |
| width, height | int NULL | |
| uploaded_by | uuid NULL | NULL for CV uploads |
| created_at | timestamptz | |

**audit_logs** [T]
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| actor_user_id | uuid NULL | |
| actor_device_id | uuid NULL | CV device |
| entity_type | text NOT NULL | e.g. `attendance_record` |
| entity_id | uuid NOT NULL | |
| action | text NOT NULL | `update`, `override`, `finalize`, `reopen`, `status_change`, `role_change`… |
| before, after | jsonb NULL | |
| reason | text NULL | |
| created_at | timestamptz | Index (org, entity_type, entity_id) |

**notifications** [T]
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid NOT NULL → users | |
| type | text NOT NULL | `insurance_expiring`, `insurance_expired`, `low_stock`, `new_violation`, `overdue_task`, `missing_dpr`, `camera_offline` |
| title, body | text | |
| link | text NULL | in-app route |
| entity_type, entity_id | text, uuid NULL | |
| dedupe_key | text NOT NULL | UNIQUE (user_id, dedupe_key) — keeps jobs idempotent |
| read_at | timestamptz NULL | |
| created_at | timestamptz | |

### 3.2 Projects & progress structure

**projects** [T][A][S]
| Column | Type | Notes |
|---|---|---|
| code | text NOT NULL | UNIQUE (organization_id, code) |
| name, client_name, address | text | |
| latitude, longitude | numeric(9,6) NULL | |
| geofence_radius_m | int NULL DEFAULT 500 | |
| start_date | date NOT NULL | |
| expected_end_date | date NOT NULL | CHECK ≥ start_date |
| actual_end_date | date NULL | |
| budget | numeric(14,2) NOT NULL DEFAULT 0 | |
| status | text NOT NULL | `planning`, `active`, `on_hold`, `completed` |
| cv_enabled | bool NOT NULL DEFAULT false | Enables end-of-day CV absent marking |

**project_ppe_requirements** [T]
| project_id | uuid PK part | |
|---|---|---|
| item | text PK part | `helmet`, `vest`, `boots`, `gloves`, `mask`, `harness` |

**milestones** [T][A][S]
| Column | Type | Notes |
|---|---|---|
| project_id | uuid NOT NULL | |
| name, description | text | |
| weight_pct | numeric(5,2) NOT NULL | Σ per project = 100 (service-validated) |
| planned_start, planned_end | date | |
| actual_start, actual_end | date NULL | |
| status | text | `not_started`, `in_progress`, `done` |
| sort_order | int | |

**tasks** [T][A][S]
| Column | Type | Notes |
|---|---|---|
| project_id, milestone_id | uuid NOT NULL | |
| contract_id | uuid NULL → contracts | Must belong to same project |
| name, description | text | |
| weight | numeric(6,2) NOT NULL DEFAULT 1 | > 0 |
| planned_start, planned_end | date | |
| actual_start, actual_end | date NULL | |
| status | text | `not_started`, `in_progress`, `blocked`, `done` |
| progress_pct | numeric(5,2) NOT NULL DEFAULT 0 | **Cached** from latest progress_update (BR-PRG-1) |
| sort_order | int | |

### 3.3 Contractors

**contractors** [T][A][S]
| Column | Type | Notes |
|---|---|---|
| type | text | `individual`, `firm` |
| name | text NOT NULL | |
| company_name | text NULL | |
| cnic, ntn | text NULL | UNIQUE (org, cnic) WHERE cnic NOT NULL |
| phone, email, address | text | |
| trade_specialty | text NULL | |
| status | text | `active`, `inactive` |

**contracts** [T][A][S]
| Column | Type | Notes |
|---|---|---|
| contractor_id, project_id | uuid NOT NULL | |
| title | text NOT NULL | |
| scope | text | |
| agreed_amount | numeric(14,2) NOT NULL | ≥ 0 |
| start_date, end_date | date | |
| status | text | `draft`, `active`, `completed`, `cancelled` |

**contractor_payments** [T][A][S]
| Column | Type | Notes |
|---|---|---|
| contract_id | uuid NOT NULL | |
| paid_on | date NOT NULL | |
| amount | numeric(14,2) NOT NULL | > 0 |
| method | text | `cash`, `bank`, `cheque`, `jazzcash`, `easypaisa` |
| reference, note | text NULL | |

### 3.4 Workforce

**workers** [T][A][S]
| Column | Type | Notes |
|---|---|---|
| contractor_id | uuid NULL → contractors | NULL = direct hire |
| full_name, father_name | text | |
| cnic | text NOT NULL | Format `#####-#######-#`; UNIQUE (org, cnic) |
| phone | text NULL | |
| photo_file_id | uuid NULL → files | |
| photo_updated_at | timestamptz NULL | For CV delta sync |
| trade | text | `mason`, `carpenter`, `electrician`, `plumber`, `steel_fixer`, `labourer`, `helper`, `other` |
| skill_level | text | `skilled`, `semi_skilled`, `unskilled` |
| emergency_contact_name, emergency_contact_phone, address | text NULL | |
| join_date | date | |
| status | text | `active`, `inactive`, `left` |
| payment_account_type | text NULL | `bank`, `jazzcash`, `easypaisa` |
| payment_account_number | text NULL | |
| biometric_consent | bool NOT NULL DEFAULT false | |
| biometric_consent_at | timestamptz NULL | |

**worker_wage_rates** [T][A]
| Column | Type | Notes |
|---|---|---|
| worker_id | uuid NOT NULL | |
| wage_type | text | `daily`, `monthly` |
| rate | numeric(14,2) NOT NULL | > 0 |
| effective_from | date NOT NULL | UNIQUE (worker_id, effective_from) |
| note | text NULL | |

**worker_assignments** [T][A]
| Column | Type | Notes |
|---|---|---|
| worker_id, project_id | uuid NOT NULL | |
| start_date | date NOT NULL | |
| end_date | date NULL | NULL = open |
| **constraint** | | `EXCLUDE USING gist (worker_id WITH =, daterange(start_date, end_date, '[]') WITH &&)` → no overlapping assignments (A-4) |

### 3.5 Attendance & CV ingestion

**attendance_records** [T][A]
| Column | Type | Notes |
|---|---|---|
| project_id, worker_id | uuid NOT NULL | |
| work_date | date NOT NULL | UNIQUE (worker_id, project_id, work_date) |
| status | text NOT NULL | `present`, `absent`, `half_day`, `leave` |
| check_in, check_out | timestamptz NULL | CHECK check_out ≥ check_in |
| overtime_hours | numeric(4,1) NOT NULL DEFAULT 0 | ≥ 0 |
| source | text NOT NULL | `manual`, `cv` |
| cv_confidence | numeric(4,3) NULL | max confidence of the day |
| flags | text[] NOT NULL DEFAULT '{}' | `low_confidence`, `single_sighting`, `liveness_failed`, `missing_exit`, `missing_entry`, `short_hours` |
| notes | text NULL | |
| locked_by_run_id | uuid NULL → payroll_runs | Non-null ⇒ read-only (BR-ATT-7) |

Index: (organization_id, project_id, work_date).

**cv_sightings** [T]
| Column | Type | Notes |
|---|---|---|
| event_id | uuid NOT NULL **UNIQUE** | Idempotency |
| device_id | uuid → cv_devices | |
| project_id, worker_id | uuid | |
| camera_id | text | |
| seen_at | timestamptz NOT NULL | |
| id_confidence | numeric(4,3) | |
| liveness | text | `passed`, `failed`, `not_checked` |
| direction | text NULL | `entry`, `exit` (v1.1) |
| applied | bool NOT NULL | Folded into the attendance record |
| note | text NULL | Why not applied: `low_confidence`, `liveness_failed`, `manual_record_exists`, `payroll_locked` |

Rejected events (not assigned, unknown worker, bad time) are answered `rejected` and not stored.
| received_at | timestamptz DEFAULT now() | |

Index: (project_id, worker_id, seen_at).

### 3.6 Payroll

**payroll_runs** [T][A]
| Column | Type | Notes |
|---|---|---|
| project_id | uuid NOT NULL | |
| scope | text NOT NULL | `direct` (direct hires) or `contractor` |
| contractor_id | uuid NULL | Required iff scope = contractor |
| period_start, period_end | date NOT NULL | |
| status | text | `draft`, `review`, `finalized`, `paid` |
| finalized_at, finalized_by | | |
| totals | jsonb | cached sums for list view |
| notes | text NULL | |

Draft runs may be hard-deleted (cascade lines/items).

**payroll_lines** [T]
| Column | Type | Notes |
|---|---|---|
| run_id, worker_id | uuid NOT NULL | UNIQUE (run_id, worker_id) |
| period | daterange NOT NULL | Copy of run period; `EXCLUDE USING gist (worker_id WITH =, period WITH &&)` → no overlapping pay for a worker (PAY-06) |
| wage_type | text | at generation |
| days_present, days_half, days_absent, days_leave | numeric(5,1) | |
| overtime_hours | numeric(6,1) | |
| base_amount, overtime_amount | numeric(14,2) | |
| additions_amount, deductions_amount, advance_recovery_amount | numeric(14,2) | sums of items |
| net_amount | numeric(14,2) | ≥ 0 |
| calc_breakdown | jsonb | per-day rate + status (explains payslip) |
| paid_on | date NULL | |
| payment_method, payment_reference | text NULL | |

**payroll_line_items** [T][A]
| Column | Type | Notes |
|---|---|---|
| line_id | uuid NOT NULL | |
| type | text | `bonus`, `allowance`, `deduction`, `advance_recovery` |
| amount | numeric(14,2) | > 0 |
| advance_id | uuid NULL → worker_advances | for `advance_recovery` |
| note | text NULL | |

**worker_advances** [T][A][S]
| Column | Type | Notes |
|---|---|---|
| worker_id, project_id | uuid | |
| given_on | date | |
| amount | numeric(14,2) | > 0 |
| recovered_amount | numeric(14,2) DEFAULT 0 | Updated on run **finalize**; CHECK ≤ amount |
| note | text NULL | |

### 3.7 Insurance

**insurance_policies** [T][A][S]
| Column | Type | Notes |
|---|---|---|
| scope | text | `worker`, `project` |
| worker_id | uuid NULL | Required iff scope = worker |
| project_id | uuid NULL | Required iff scope = project |
| policy_type | text | `accident`, `life`, `health`, `group_life`, `car`, `third_party`, `social_security`, `other` |
| provider, policy_number | text | |
| coverage_amount, premium_amount | numeric(14,2) NULL | |
| start_date, end_date | date NOT NULL | CHECK end ≥ start |
| document_file_id | uuid NULL | |
| notes | text NULL | |

Status (`active`/`expiring_soon`/`expired`) is **computed** at query time (BR-INS-1).

**insurance_policy_workers** [T] — group coverage: (policy_id, worker_id) PK.

### 3.8 Materials

**materials** [T][A][S] — name, category (`cement`, `steel`, `sand`, `bricks`, `aggregate`, `wood`, `electrical`, `plumbing`, `paint`, `other`), unit (`bag`, `ton`, `kg`, `cft`, `nos`, `m`, `sqft`, `litre`), default_unit_price numeric NULL, reorder_level numeric NULL. UNIQUE (org, lower(name), unit).

**suppliers** [T][A][S] — name, contact_person, phone, email, address, notes.

**project_material_plans** [T][A] — (project_id, material_id) PK, planned_qty, reorder_level (overrides material default).

**project_material_stock** [T]
| Column | Type | Notes |
|---|---|---|
| project_id, material_id | uuid | PK |
| balance | numeric(14,3) NOT NULL | **CHECK (balance ≥ 0)** — DB enforces BR-MAT-1 |
| updated_at | timestamptz | |

Updated in the same transaction as each `material_transactions` insert (row lock `FOR UPDATE`).

**material_transactions** [T][A]
| Column | Type | Notes |
|---|---|---|
| project_id, material_id | uuid NOT NULL | |
| type | text | `received`, `consumed`, `returned`, `transfer_out`, `transfer_in`, `adjusted` |
| quantity | numeric(14,3) NOT NULL | > 0 |
| signed_quantity | numeric(14,3) NOT NULL | + for received/transfer_in/adjust-up, − otherwise |
| unit_price | numeric(14,2) NULL | received |
| total_cost | numeric(14,2) GENERATED (quantity × unit_price) | |
| txn_date | date NOT NULL | ≤ today |
| supplier_id | uuid NULL | received/returned |
| challan_no | text NULL | |
| task_id | uuid NULL | consumed |
| transfer_group_id | uuid NULL | pairs transfer_out ↔ transfer_in |
| reason | text NULL | required for adjusted |
| photo_file_id | uuid NULL | |
| note | text NULL | |

Transactions are immutable; corrections via `adjusted`.

### 3.9 Progress & DPR

**progress_updates** [T][A]
| Column | Type | Notes |
|---|---|---|
| project_id, task_id | uuid | |
| previous_pct, new_pct | numeric(5,2) | |
| effective_date | date NOT NULL | ≤ today, ≥ project start |
| note | text NULL | |
| is_late | bool | effective_date < created_at::date (org tz) |
| daily_report_id | uuid NULL | linked when added via DPR |

**progress_update_photos** [T] — (update_id, file_id).

**daily_reports** [T][A]
| Column | Type | Notes |
|---|---|---|
| project_id | uuid | |
| report_date | date | UNIQUE (project_id, report_date) |
| summary | text | |
| weather | text NULL | `clear`, `hot`, `cloudy`, `rain`, `dust_storm`, `cold`, `other` |
| manpower | jsonb | Snapshot at submit: totals by trade + contractor |
| materials_used | jsonb | Snapshot at submit: consumed per material |
| status | text | `draft`, `submitted` |
| submitted_at, submitted_by | | |
| reopened_at, reopened_by, reopen_reason | | |
| is_late | bool | |

**dpr_issues** [T] — daily_report_id, category (`material_shortage`, `labour_shortage`, `weather`, `design_change`, `equipment`, `safety`, `other`), description.
**dpr_photos** [T] — daily_report_id, file_id, caption.

### 3.10 Safety

**safety_violations** [T][A]
| Column | Type | Notes |
|---|---|---|
| project_id | uuid | |
| worker_id | uuid NULL | NULL = anonymous |
| contractor_id | uuid NULL | Derived at detection/tag time (BR-SAF-1) |
| violation_types | text[] NOT NULL | `no_helmet`, `no_vest`, `no_boots`, `no_gloves`, `no_mask`, `no_harness` |
| detected_at | timestamptz | |
| source | text | `manual`, `cv` |
| event_id | uuid NULL UNIQUE | CV idempotency |
| device_id | uuid NULL | |
| camera_id, track_id | text NULL | |
| id_confidence | numeric(4,3) NULL | |
| ppe_details, person_bbox | jsonb NULL | |
| violation_duration_seconds | numeric(6,1) NULL | |
| snapshot_file_id, face_crop_file_id | uuid NULL | |
| status | text | `open`, `acknowledged`, `resolved`, `dismissed` |
| reviewed_by, reviewed_at | | |
| resolution_note | text NULL | |
| description | text NULL | manual entries |

Index: (project_id, detected_at), (worker_id).

**safety_incidents** [T][A]
| Column | Type | Notes |
|---|---|---|
| project_id | uuid | |
| type | text | `near_miss`, `injury`, `property_damage`, `fatality` |
| severity | text | `low`, `medium`, `high`, `critical` |
| occurred_at | timestamptz | |
| location | text | |
| description, immediate_action | text | |
| status | text | `open`, `investigating`, `closed` |
| violation_id | uuid NULL | |
| closed_at, closed_by | | |

**incident_workers** [T] — (incident_id, worker_id) PK, injury_description.
**incident_photos** [T] — (incident_id, file_id).

### 3.11 CV devices

**cv_devices** [T][A]
| Column | Type | Notes |
|---|---|---|
| name | text | |
| key_prefix | text UNIQUE | first 8 chars, for lookup |
| key_hash | text | SHA-256(secret + pepper) |
| is_active | bool | |
| revoked_at | timestamptz NULL | |
| last_seen_at | timestamptz NULL | |
| service_version | text NULL | |
| last_heartbeat | jsonb NULL | raw last payload |

**cv_device_projects** [T] — (device_id, project_id) PK.
**cv_cameras** [T] — device_id, camera_id (UNIQUE per device), role (`attendance`/`safety`), status, fps, last_seen_at, error.
**cv_enrollment_failures** [T] — (device_id, worker_id) PK, reason, reported_at (replaced by every heartbeat).
**cv_closed_days** [T] — (project_id, work_date) PK, closed_at. End-of-day job ran (idempotency, D-051).

---

## 4. Derived values (not stored, or cached with source of truth noted)

| Value | Source of truth | Cached in |
|---|---|---|
| Task % | latest `progress_updates` | `tasks.progress_pct` |
| Milestone %, project % | tasks | computed on read |
| Stock balance | `material_transactions` | `project_material_stock.balance` |
| Contract balance | contracts − payments | computed |
| Insurance status | dates + org window | computed |
| Payroll totals | lines | `payroll_runs.totals` |

A maintenance script can recompute every cache from its source (consistency check for demo).

## 5. Seed data (demo)

1 org "Demo Builders" · users: 1 OA, 2 SM, 2 CT, 1 VW · 2 projects · 3 contractors · 40 workers with wage history · 14 days attendance (mix manual + CV) · 1 finalized + 1 draft payroll run · policies (one expiring) · 10 materials + 30 transactions · milestones/tasks with progress · 5 DPRs · 8 violations (identified + anonymous) · 2 incidents · 1 CV device.
