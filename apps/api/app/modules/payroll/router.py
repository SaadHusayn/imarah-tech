import csv
import io
import re
import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import NotFound
from app.core.pdf import data_uri, render_pdf
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user
from app.modules.contractors.models import Contractor
from app.modules.files.models import StoredFile
from app.modules.orgs.service import get_org
from app.modules.payroll import service
from app.modules.payroll.models import PayrollLine
from app.modules.payroll.schemas import (
    AdvanceCreate,
    AdvanceOut,
    ItemCreate,
    MarkPaid,
    RunCreate,
    RunDetail,
    RunOut,
)
from app.modules.workforce.models import Worker

router = APIRouter(tags=["payroll"])

TRADE = {
    "mason": "Mason",
    "carpenter": "Carpenter",
    "electrician": "Electrician",
    "plumber": "Plumber",
    "steel_fixer": "Steel fixer",
    "labourer": "Labourer",
    "helper": "Helper",
    "other": "Other",
}
METHOD = {
    "cash": "cash",
    "bank": "bank transfer",
    "cheque": "cheque",
    "jazzcash": "JazzCash",
    "easypaisa": "Easypaisa",
}


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "file"


@router.get("/projects/{project_id}/payroll-runs", response_model=list[RunOut])
def list_runs(
    project_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> list[RunOut]:
    return service.list_runs(db, user, project_id)


@router.post("/projects/{project_id}/payroll-runs", response_model=RunDetail, status_code=201)
def create_run(
    project_id: uuid.UUID,
    data: RunCreate,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> RunDetail:
    return service.create_run(db, user, project_id, data.period_date, data.notes)


@router.get("/payroll-runs/{run_id}", response_model=RunDetail)
def get_run(
    run_id: uuid.UUID, user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> RunDetail:
    return service.get_run(db, user, run_id)


@router.delete("/payroll-runs/{run_id}", status_code=204)
def delete_run(
    run_id: uuid.UUID, user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> Response:
    service.delete_run(db, user, run_id)
    return Response(status_code=204)


@router.post("/payroll-runs/{run_id}/regenerate", response_model=RunDetail)
def regenerate(
    run_id: uuid.UUID, user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> RunDetail:
    return service.regenerate(db, user, run_id)


@router.post("/payroll-runs/{run_id}/submit-review", response_model=RunDetail)
def submit_review(
    run_id: uuid.UUID, user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> RunDetail:
    return service.submit_review(db, user, run_id)


@router.post("/payroll-runs/{run_id}/finalize", response_model=RunDetail)
def finalize(
    run_id: uuid.UUID, user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> RunDetail:
    return service.finalize(db, user, run_id)


@router.post("/payroll-lines/{line_id}/items", response_model=RunDetail, status_code=201)
def add_item(
    line_id: uuid.UUID,
    data: ItemCreate,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> RunDetail:
    return service.add_item(db, user, line_id, data)


@router.delete("/payroll-line-items/{item_id}", response_model=RunDetail)
def delete_item(
    item_id: uuid.UUID, user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> RunDetail:
    return service.delete_item(db, user, item_id)


@router.post("/payroll-lines/{line_id}/mark-paid", response_model=RunDetail)
def mark_paid(
    line_id: uuid.UUID,
    data: MarkPaid,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> RunDetail:
    return service.mark_paid(db, user, line_id, data)


@router.get("/payroll-lines/{line_id}/payslip.pdf", response_class=Response)
def payslip(
    line_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> Response:
    line_row = db.scalar(
        select(PayrollLine).where(
            PayrollLine.id == line_id, PayrollLine.organization_id == user.org_id
        )
    )
    if line_row is None:
        raise NotFound("Payroll line not found")
    detail = service.get_run(db, user, line_row.run_id)  # scope check
    line = next(x for x in detail.lines if x.id == line_id)
    worker = db.get(Worker, line.worker_id)
    assert worker is not None
    employer = "Direct hire"
    if worker.contractor_id:
        c = db.get(Contractor, worker.contractor_id)
        employer = (c.company_name or c.name) if c else employer
    org = get_org(db, user.org_id)
    logo = None
    if org.logo_file_id:
        f = db.get(StoredFile, org.logo_file_id)
        if f:
            logo = data_uri(storage.get(f.storage_key), f.mime_type)
    pdf = render_pdf(
        "payslip.html",
        org=org,
        logo=logo,
        run=detail,
        line=line,
        worker=worker,
        employer=employer,
        trade_label=TRADE.get(line.trade, line.trade),
        method_label=METHOD.get(line.payment_method or "", ""),
    )
    name = f"payslip-{_slug(line.worker_name)}-{detail.period_start}.pdf"
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/payroll-runs/{run_id}/export.csv", response_class=Response)
def export_csv(
    run_id: uuid.UUID, user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> Response:
    detail = service.get_run(db, user, run_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "worker", "trade", "wage_type", "present", "half_days", "absent", "leave", "not_marked",
            "overtime_hours", "base", "overtime", "additions", "deductions",
            "advance_recovery", "net",
            "paid_on", "method", "reference",
        ]
    )  # fmt: skip
    for x in detail.lines:
        w.writerow(
            [
                x.worker_name, x.trade, x.wage_type, x.days_present, x.days_half, x.days_absent,
                x.days_leave, x.days_unmarked, x.overtime_hours, x.base_amount, x.overtime_amount,
                x.additions_amount, x.deductions_amount, x.advance_recovery_amount, x.net_amount,
                x.paid_on or "", x.payment_method or "", x.payment_reference or "",
            ]
        )  # fmt: skip
    name = f"payroll-{detail.project_code}-{detail.period_start}-{detail.scope}.csv"
    return Response(
        "﻿" + buf.getvalue(),  # BOM so Excel opens UTF-8 correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{_slug(name[:-4])}.csv"'},
    )


@router.get("/workers/{worker_id}/advances", response_model=list[AdvanceOut])
def list_advances(
    worker_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> list[AdvanceOut]:
    return service.list_advances(db, user, worker_id)


@router.post("/workers/{worker_id}/advances", response_model=AdvanceOut, status_code=201)
def create_advance(
    worker_id: uuid.UUID,
    data: AdvanceCreate,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> AdvanceOut:
    return service.create_advance(db, user, worker_id, data)
