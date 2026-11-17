# Phase 3 — Materials & Insurance

**Goal:** site manager records material deliveries and consumption with live stock and cost; admins track insurance policies with expiry status.

**Target:** Day 4–5 · **Branch:** `feature/phase-3-materials-insurance` · **Depends on:** Phase 1

## Scope

MAT-01…07; INS-01…05; BR-MAT-1, BR-INS-1.

## Tasks

### Backend
- [ ] Migration `0004_materials_insurance`: materials, suppliers, project_material_plans, project_material_stock (CHECK ≥ 0), material_transactions, insurance_policies, insurance_policy_workers.
- [ ] **materials**: catalog CRUD, suppliers CRUD, plans PUT, transactions POST (lock stock row `FOR UPDATE`, update balance, map DB check violation → `STOCK_NEGATIVE`), transfer = paired out/in in one transaction, stock view (balance, planned, variance %, low-stock flag, cost to date).
- [ ] **insurance**: policies CRUD with scope rules (CT only own workers' policies), document upload, group workers PUT, computed status, uninsured-workers query (active assigned workers without active own/group policy).

### Frontend
- [ ] Materials catalog + suppliers pages (settings-like).
- [ ] Project → Materials tab: stock table (balance, planned, variance, low-stock badge, cost), "Add transaction" sheet (type-driven form: supplier/challan/price for received; task for consumed; target project for transfer; reason for adjusted), transaction ledger with filters.
- [ ] Insurance: policies list (status badges, filters), create/edit (scope switch), document upload/view; worker profile + project page insurance sections; uninsured workers list.

### Tests
- [ ] Balance math across all transaction types; negative prevented (DB + API 409).
- [ ] Transfer atomicity (both sides or none).
- [ ] Insurance status boundaries (today, window edge, expired).
- [ ] Uninsured-workers query with own vs group coverage.
- [ ] CT read-only on materials.

## Deliverables

Receive 200 bags cement from supplier → consume 50 against a task → stock 150, cost shown vs budget; low-stock badge appears below reorder level; one worker policy shows "expiring soon".

## Stretch

MAT-05 variance report polish · INS-05 uninsured view (S).
