"""Dashboard, project overview and reports R1–R9 (05-api-contract §2.12).

Every report answers JSON by default; ``format=csv`` / ``format=pdf`` stream a file where
D-027 says so. R3 (payslip) stays at ``/payroll-lines/{id}/payslip.pdf``.
"""

import csv
import io
import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.common.enums import PolicyStatus
from app.core.db import get_db
from app.core.pdf import data_uri, render_pdf
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user
from app.modules.files.models import StoredFile
from app.modules.orgs.service import get_org
from app.modules.payroll import service as payroll_service
from app.modules.payroll.router import TRADE
from app.modules.payroll.router import export_csv as payroll_csv
from app.modules.payroll.schemas import RunDetail
from app.modules.reports import charts, service
from app.modules.reports.schemas import (
    AttendanceReport,
    Dashboard,
    InsuranceReport,
    LedgerReport,
    MaterialsReport,
    ProgressReport,
    ProjectOverview,
    ProjectSummary,
    SafetyReport,
)

router = APIRouter(tags=["reports"])
User = Depends(require_org_user)
Db = Depends(get_db)
Store = Depends(get_storage)
Csv = Literal["json", "csv"]
Pdf = Literal["json", "pdf"]


# ---- helpers ------------------------------------------------------------------------
def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-").lower() or "report"


def _csv(name: str, header: list[str], rows: list[list[Any]]) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows([["" if v is None else v for v in r] for r in rows])
    return Response(
        "﻿" + buf.getvalue(),  # BOM so Excel opens UTF-8 correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{_slug(name)}.csv"'},
    )


def _pdf(
    db: Session, storage: Storage, user: CurrentUser, template: str, name: str, **ctx: Any
) -> Response:
    org = get_org(db, user.org_id)
    logo = None
    if org.logo_file_id:
        f = db.get(StoredFile, org.logo_file_id)
        if f:
            logo = data_uri(storage.get(f.storage_key), f.mime_type)
    pdf = render_pdf(template, org=org, logo=logo, tz=org.timezone, **ctx)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{_slug(name)}.pdf"'},
    )


def _n(v: Decimal) -> str:
    return f"{v.normalize():f}"


# ---- dashboards ----------------------------------------------------------------------
@router.get("/dashboard", response_model=Dashboard)
def dashboard(user: CurrentUser = User, db: Session = Db) -> Dashboard:
    return service.dashboard(db, user)


@router.get("/projects/{project_id}/overview", response_model=ProjectOverview)
def overview(project_id: uuid.UUID, user: CurrentUser = User, db: Session = Db) -> ProjectOverview:
    return service.overview(db, user, project_id)


# ---- R1 attendance ------------------------------------------------------------------------
@router.get("/reports/attendance", response_model=AttendanceReport)
def attendance(
    project_id: uuid.UUID,
    start: date = Query(..., alias="from"),
    end: date = Query(..., alias="to"),
    contractor_id: uuid.UUID | None = None,
    format: Csv = "json",
    user: CurrentUser = User,
    db: Session = Db,
) -> Any:
    r = service.attendance_report(db, user, project_id, start, end, contractor_id)
    if format == "json":
        return r
    days = [d.strftime("%d %b") for d in r.days]
    if r.rows is None:  # viewer: daily totals only
        return _csv(
            f"attendance-{r.project_code}-{start}-{end}",
            ["date", "present", "half_day", "absent", "leave"],
            [[d.day, d.present, d.half_day, d.absent, d.leave] for d in r.daily],
        )
    return _csv(
        f"attendance-{r.project_code}-{start}-{end}",
        [
            "worker",
            "trade",
            "employer",
            *days,
            "present",
            "half_day",
            "absent",
            "leave",
            "overtime_hours",
            "man_days",
        ],
        [
            [
                x.full_name,
                TRADE.get(x.trade, x.trade),
                x.employer,
                *x.days,
                x.present,
                x.half_day,
                x.absent,
                x.leave,
                _n(x.overtime_hours),
                _n(x.man_days),
            ]
            for x in r.rows
        ],
    )


# ---- R2 payroll summary ---------------------------------------------------------------------
@router.get("/reports/payroll/{run_id}", response_model=RunDetail)
def payroll(
    run_id: uuid.UUID,
    format: Literal["json", "csv", "pdf"] = "json",
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> Any:
    if format == "csv":
        return payroll_csv(run_id, user, db)
    run = payroll_service.get_run(db, user, run_id)
    if format == "json":
        return run
    return _pdf(
        db,
        storage,
        user,
        "payroll_summary.html",
        f"payroll-{run.project_code}-{run.period_start}-{run.scope}",
        run=run,
        trade=TRADE,
    )


# ---- R4 contractor ledger -------------------------------------------------------------------
@router.get("/reports/contractor-ledger", response_model=LedgerReport)
def contractor_ledger(
    contractor_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
    format: Csv = "json",
    user: CurrentUser = User,
    db: Session = Db,
) -> Any:
    r = service.ledger_report(db, user, contractor_id, project_id)
    if format == "json":
        return r
    rows: list[list[Any]] = []
    for lc in r.contracts:
        c = lc.contract
        rows.append(
            [
                c.contractor_name,
                c.project_code,
                c.title,
                c.status,
                "contract",
                c.start_date,
                c.agreed_amount,
                "",
                "",
                "",
                c.balance,
            ]
        )
        rows += [
            [
                c.contractor_name,
                c.project_code,
                c.title,
                c.status,
                "payment",
                p.paid_on,
                "",
                p.amount,
                p.method,
                p.reference,
                "",
            ]
            for p in lc.payments
        ]
    return _csv(
        "contractor-ledger",
        [
            "contractor",
            "project",
            "contract",
            "status",
            "entry",
            "date",
            "agreed",
            "paid",
            "method",
            "reference",
            "balance",
        ],
        rows,
    )


# ---- R5 materials -------------------------------------------------------------------------
@router.get("/reports/materials", response_model=MaterialsReport)
def materials(
    project_id: uuid.UUID,
    start: date = Query(..., alias="from"),
    end: date = Query(..., alias="to"),
    format: Csv = "json",
    user: CurrentUser = User,
    db: Session = Db,
) -> Any:
    r = service.materials_report(db, user, project_id, start, end)
    if format == "json":
        return r
    return _csv(
        f"materials-{r.project_code}-{start}-{end}",
        [
            "material",
            "unit",
            "received",
            "consumed",
            "returned",
            "transfer_in",
            "transfer_out",
            "adjusted",
            "received_cost",
            "balance_now",
            "reorder_level",
            "low_stock",
            "planned_qty",
            "used_pct_of_plan",
            "cost_to_date",
        ],
        [
            [x.name, x.unit]
            + [_n(getattr(x.period, k)) for k in ("received", "consumed", "returned")]
            + [_n(x.period.transfer_in), _n(x.period.transfer_out), _n(x.period.adjusted)]
            + [x.period.received_cost, _n(x.balance), x.reorder_level, "yes" if x.low_stock else ""]
            + [x.planned_qty, x.used_pct_of_plan, x.cost_to_date]
            for x in r.rows
        ],
    )


# ---- R6 progress ----------------------------------------------------------------------------
@router.get("/reports/progress", response_model=ProgressReport)
def progress(
    project_id: uuid.UUID,
    start: date = Query(..., alias="from"),
    end: date = Query(..., alias="to"),
    format: Pdf = "json",
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> Any:
    r = service.progress_report(db, user, project_id, start, end)
    if format == "json":
        return r
    return _pdf(
        db,
        storage,
        user,
        "progress.html",
        f"progress-{r.project_code}-{start}-{end}",
        r=r,
        chart=charts.progress_svg(r.series),
    )


# ---- R7 safety ------------------------------------------------------------------------------
@router.get("/reports/safety", response_model=SafetyReport)
def safety(
    project_id: uuid.UUID,
    start: date = Query(..., alias="from"),
    end: date = Query(..., alias="to"),
    format: Csv = "json",
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> Any:
    r = service.safety_report(db, storage, user, project_id, start, end)
    if format == "json":
        return r
    return _csv(
        f"safety-{r.project_code}-{start}-{end}",
        [
            "detected_at",
            "violations",
            "worker",
            "contractor",
            "source",
            "camera",
            "status",
            "resolution_note",
        ],
        [
            [
                v.detected_at.isoformat(),
                " ".join(v.violation_types),
                v.worker_name,
                v.contractor_name,
                v.source,
                v.camera_id,
                v.status,
                v.resolution_note,
            ]
            for v in r.violations
        ],
    )


# ---- R8 insurance ---------------------------------------------------------------------------
@router.get("/reports/insurance", response_model=InsuranceReport)
def insurance(
    project_id: uuid.UUID | None = None,
    status: PolicyStatus | None = None,
    format: Csv = "json",
    user: CurrentUser = User,
    db: Session = Db,
) -> Any:
    r = service.insurance_report(db, user, project_id, status)
    if format == "json":
        return r
    return _csv(
        f"insurance-{r.today}",
        [
            "policy_number",
            "type",
            "provider",
            "covers",
            "project",
            "start",
            "end",
            "status",
            "days_to_expiry",
            "coverage",
            "premium",
        ],
        [
            [
                p.policy_number,
                p.policy_type,
                p.provider,
                p.worker_name or "Site",
                p.project_code,
                p.start_date,
                p.end_date,
                p.status,
                p.days_to_expiry,
                p.coverage_amount,
                p.premium_amount,
            ]
            for p in r.policies
        ],
    )


# ---- R9 project summary ------------------------------------------------------------------------
@router.get("/reports/project-summary/{project_id}", response_model=ProjectSummary)
def project_summary(
    project_id: uuid.UUID,
    format: Pdf = "json",
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> Any:
    r = service.project_summary(db, user, project_id)
    if format == "json":
        return r
    return _pdf(
        db,
        storage,
        user,
        "project_summary.html",
        f"project-summary-{r.code}-{r.overview.today}",
        r=r,
        chart=charts.progress_svg(r.overview.progress_trend),
        attendance_chart=charts.attendance_svg(r.overview.attendance_trend),
        now=datetime.now(),
    )
