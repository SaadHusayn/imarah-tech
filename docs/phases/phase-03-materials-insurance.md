# Phase 3 — Materials & Insurance

**Goal:** site manager records material deliveries and consumption with live stock and cost; admins track insurance policies with expiry status.

**Target:** Day 4–5 · **Branch:** `feature/phase-3-materials-insurance` · **Depends on:** Phase 1 · **Status:** ✅ done (2026-11-18), browser click-through pending

## Scope

MAT-01…07; INS-01…05; BR-MAT-1, BR-INS-1.

## Tasks

### Backend
- [x] Migration `0004_materials_insurance`: materials (case-insensitive unique name per unit), suppliers, project_material_plans, project_material_stock (`CHECK balance >= 0`), material_transactions (computed `total_cost`, adjust needs reason), insurance_policies (scope/target CHECK), insurance_policy_workers. Round-trip + `alembic check` clean.
- [x] **materials**: catalog CRUD (unit locked once used, archive blocked while in stock), suppliers CRUD, plans PUT, transactions (received / consumed / returned / transfer / adjusted) with row-locked balance, `STOCK_NEGATIVE` (with available qty), paired transfer in one transaction, default/average pricing, task + date rules, photo upload, ledger with filters, stock view (balance, received, consumed, planned %, over-plan, low stock, cost, avg cost, cost vs budget).
- [x] **insurance**: policies CRUD scoped by role, computed status incl. `upcoming`, status filter in SQL, document upload (PDF/image), group coverage, uninsured-workers query, worker filter includes group policies.

### Frontend
- [x] Nav: Materials, Insurance.
- [x] Materials page: catalog + suppliers tabs with create/edit.
- [x] Project → Materials tab: cost / budget / low-stock tiles, stock table with badges and quick "Use", movement sheet (5 types, type-driven fields, camera photo), planned quantities dialog (keeps project reorder overrides), paginated ledger with material filter.
- [x] Insurance page: list with scope/status filters, create/edit, upload/view document, covered workers, remove.
- [x] Project → Insurance tab: uninsured-on-site card, site & group policies.
- [x] Worker profile: Insurance card (own + group, add policy).

### Tests (API: 108 total, 13 new)
- [x] Catalog uniqueness (case-insensitive, per unit), viewer read-only.
- [x] Ledger maths across received / consumed / returned / adjusted; negative prevented with available qty; rejected movement leaves no trace; default price; cost and % of budget.
- [x] Transfer: both sides atomic, same-project and over-balance rejected, value moves at average cost.
- [x] Plans: over-plan %, low stock from catalog default, project override wins.
- [x] Date / task rules; SM non-member 404; viewer read-only; other org 404.
- [x] Insurance status boundaries (unit); worker + project policies; expiring filter; group coverage + uninsured; contractor rules; viewer and SM scope; document upload; archive; tenancy.

## Verification log (2026-11-18)

| Check | Result |
|---|---|
| `ruff`, `mypy app` | ✅ clean |
| `pytest` | ✅ 108 passed |
| Web `eslint`, `tsc`, `vitest`, `next build` | ✅ |
| E2E via Next proxy: receive 500 bags with challan + photo, steel at catalog price, consume, over-consumption 409 (80 available), transfer 40 to Tower B at avg cost, low-stock flag, project material cost Rs 1,781,300; 2 uninsured → worker policy (expiring soon) + group life policy → 0 uninsured, policy PDF, expiring list; 4 pages 200 | ✅ 17/17 |
| Visual click-through in a browser | ⏳ Saad |

## Stretch
- [ ] Low-stock / expiry **notifications** — Phase 6 (flags and lists exist now).
- [ ] Purchase orders — out of scope v1 (D-024).
