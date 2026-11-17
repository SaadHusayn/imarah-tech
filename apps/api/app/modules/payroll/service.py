"""Payroll runs (PAY-01…06): generate from attendance + wage history, adjust, finalize, pay.

Lifecycle: draft → review → finalized → paid (D-022). Finalizing locks the covered
attendance (BR-ATT-7) and books advance recoveries. A run is rejected as stale if
attendance changed after it was generated.
"""

import hashlib
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.common.audit import record_audit
from app.common.enums import LineItemType, PayrollScope, PayrollStatus, Role, Trade
from app.common.validators import raise_conflict_from
from app.core.errors import Conflict, DomainError, Forbidden, NotFound
from app.modules.attendance.models import AttendanceRecord
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contractor
from app.modules.orgs.schemas import OrgSettings
from app.modules.orgs.service import get_org, org_today
from app.modules.payroll import calc
from app.modules.payroll.models import PayrollLine, PayrollLineItem, PayrollRun, WorkerAdvance
from app.modules.payroll.schemas import (
    AdvanceCreate,
    AdvanceOut,
    ItemCreate,
    ItemOut,
    LineOut,
    MarkPaid,
    RunDetail,
    RunOut,
    RunTotals,
)
from app.modules.projects.access import get_project
from app.modules.projects.models import Project, ProjectMember
from app.modules.workforce.models import Worker, WorkerAssignment, WorkerWageRate

_EDITABLE = (PayrollStatus.DRAFT.value, PayrollStatus.REVIEW.value)
_FINAL = (PayrollStatus.FINALIZED.value, PayrollStatus.PAID.value)
_LINE_CONFLICTS = {
    "ex_payroll_lines_no_overlap": (
        "PAYROLL_OVERLAP",
        "Some workers are already in another payroll run for these dates on this project",
    )
}


# ---- access -----------------------------------------------------------------------
def _is_member(db: Session, user: CurrentUser, project_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(ProjectMember.user_id).where(
                ProjectMember.project_id == project_id, ProjectMember.user_id == user.id
            )
        )
        is not None
    )


def _can_edit(db: Session, user: CurrentUser, run: PayrollRun) -> bool:
    """Who runs payroll (P3): contractor for own crew; OA / member SM for direct hires."""
    if run.scope == PayrollScope.CONTRACTOR.value:
        return user.role == Role.CONTRACTOR and user.contractor_id == run.contractor_id
    if user.role == Role.ORG_ADMIN:
        return True
    return user.role == Role.SITE_MANAGER and _is_member(db, user, run.project_id)


def _run_for(
    db: Session, user: CurrentUser, run_id: uuid.UUID, *, write: bool = False
) -> PayrollRun:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot access payroll")
    run = db.scalar(
        select(PayrollRun).where(PayrollRun.id == run_id, PayrollRun.organization_id == user.org_id)
    )
    if run is None:
        raise NotFound("Payroll run not found")
    get_project(db, user, run.project_id)  # scope (404 if out of scope)
    if user.role == Role.CONTRACTOR and run.contractor_id != user.contractor_id:
        raise NotFound("Payroll run not found")
    if write and not _can_edit(db, user, run):
        raise Forbidden("You can view this payroll run but not change it")
    return run


def _editable(run: PayrollRun) -> None:
    if run.status not in _EDITABLE:
        raise Conflict("Run is finalized and can no longer be changed", code="RUN_NOT_EDITABLE")


# ---- outputs ----------------------------------------------------------------------
def _run_out(db: Session, user: CurrentUser, run: PayrollRun) -> RunOut:
    project = db.get(Project, run.project_id)
    contractor = db.get(Contractor, run.contractor_id) if run.contractor_id else None
    assert project is not None
    return RunOut(
        id=run.id,
        project_id=run.project_id,
        project_code=project.code,
        project_name=project.name,
        scope=run.scope,
        contractor_id=run.contractor_id,
        contractor_name=contractor.company_name or contractor.name if contractor else None,
        period_start=run.period_start,
        period_end=run.period_end,
        status=run.status,
        totals=RunTotals.model_validate(run.totals or {}),
        generated_at=run.generated_at,
        finalized_at=run.finalized_at,
        notes=run.notes,
        created_at=run.created_at,
        can_edit=_can_edit(db, user, run),
    )


def _lines(db: Session, run_id: uuid.UUID) -> list[LineOut]:
    rows = db.execute(
        select(PayrollLine, Worker.full_name, Worker.trade)
        .join(Worker, Worker.id == PayrollLine.worker_id)
        .where(PayrollLine.run_id == run_id)
        .order_by(Worker.full_name)
    ).all()
    items: dict[uuid.UUID, list[ItemOut]] = defaultdict(list)
    for it in db.scalars(
        select(PayrollLineItem)
        .where(PayrollLineItem.line_id.in_([r[0].id for r in rows]))
        .order_by(PayrollLineItem.created_at)
    ):
        items[it.line_id].append(ItemOut.model_validate(it))
    return [
        LineOut(
            id=line.id,
            worker_id=line.worker_id,
            worker_name=name,
            trade=Trade(trade),
            wage_type=line.wage_type,
            days_present=line.days_present,
            days_half=line.days_half,
            days_absent=line.days_absent,
            days_leave=line.days_leave,
            days_unmarked=line.days_unmarked,
            overtime_hours=line.overtime_hours,
            base_amount=line.base_amount,
            overtime_amount=line.overtime_amount,
            additions_amount=line.additions_amount,
            deductions_amount=line.deductions_amount,
            advance_recovery_amount=line.advance_recovery_amount,
            net_amount=line.net_amount,
            paid_on=line.paid_on,
            payment_method=line.payment_method,
            payment_reference=line.payment_reference,
            items=items[line.id],
            breakdown=line.calc_breakdown or {},
        )
        for line, name, trade in rows
    ]


def run_detail(db: Session, user: CurrentUser, run: PayrollRun) -> RunDetail:
    return RunDetail(**_run_out(db, user, run).model_dump(), lines=_lines(db, run.id))


def _refresh_totals(db: Session, run: PayrollRun) -> None:
    db.flush()
    lines = list(db.scalars(select(PayrollLine).where(PayrollLine.run_id == run.id)))
    z = Decimal("0")
    payable = [x for x in lines if x.net_amount > 0]
    run.totals = RunTotals(
        workers=len(lines),
        base=sum((x.base_amount for x in lines), z),
        overtime=sum((x.overtime_amount for x in lines), z),
        additions=sum((x.additions_amount for x in lines), z),
        deductions=sum((x.deductions_amount for x in lines), z),
        advance_recovery=sum((x.advance_recovery_amount for x in lines), z),
        net=sum((x.net_amount for x in lines), z),
        paid_lines=sum(1 for x in payable if x.paid_on),
        payable_lines=len(payable),
        # Only unmarked days that were paid as zero (daily wage) need attention (D-047).
        unmarked_days=Decimal(
            sum(
                1
                for x in lines
                for d in (x.calc_breakdown or {}).get("days", [])
                if d.get("status") is None
                and not d.get("day_off")
                and Decimal(d.get("units", "0")) == 0
            )
        ),
    ).model_dump(mode="json")


# ---- generation -------------------------------------------------------------------
def _rules(settings: OrgSettings) -> calc.Rules:
    return calc.Rules(work_days=frozenset(settings.work_days), ot_multiplier=settings.ot_multiplier)


def _workers_in_scope(db: Session, run: PayrollRun) -> dict[uuid.UUID, list[tuple[date, date]]]:
    """Workers (in the run's scope) with assignment days on the project in the period."""
    stmt = (
        select(WorkerAssignment.worker_id, WorkerAssignment.start_date, WorkerAssignment.end_date)
        .join(Worker, Worker.id == WorkerAssignment.worker_id)
        .where(
            WorkerAssignment.project_id == run.project_id,
            WorkerAssignment.start_date <= run.period_end,
            or_(WorkerAssignment.end_date.is_(None), WorkerAssignment.end_date >= run.period_start),
        )
    )
    if run.scope == PayrollScope.CONTRACTOR.value:
        stmt = stmt.where(Worker.contractor_id == run.contractor_id)
    else:
        stmt = stmt.where(Worker.contractor_id.is_(None))
    spans: dict[uuid.UUID, list[tuple[date, date]]] = defaultdict(list)
    for wid, start, end in db.execute(stmt):
        spans[wid].append(
            (max(start, run.period_start), min(end or run.period_end, run.period_end))
        )
    return spans


def _outstanding(
    db: Session, worker_id: uuid.UUID, project_id: uuid.UUID, run_id: uuid.UUID
) -> list[calc.Outstanding]:
    """Unrecovered advances, minus amounts already earmarked by other not-yet-final runs."""
    pending = dict(
        db.execute(
            select(PayrollLineItem.advance_id, func.sum(PayrollLineItem.amount))
            .join(PayrollLine, PayrollLine.id == PayrollLineItem.line_id)
            .join(PayrollRun, PayrollRun.id == PayrollLine.run_id)
            .where(
                PayrollLineItem.type == LineItemType.ADVANCE_RECOVERY.value,
                PayrollRun.status.in_(_EDITABLE),
                PayrollRun.id != run_id,
                PayrollLine.worker_id == worker_id,
            )
            .group_by(PayrollLineItem.advance_id)
        ).all()
    )
    out = []
    for adv in db.scalars(
        select(WorkerAdvance).where(
            WorkerAdvance.worker_id == worker_id,
            WorkerAdvance.project_id == project_id,
            WorkerAdvance.archived_at.is_(None),
        )
    ):
        remaining = adv.amount - adv.recovered_amount - Decimal(pending.get(adv.id, 0) or 0)
        if remaining > 0:
            out.append(calc.Outstanding(adv.id, adv.given_on, remaining))
    return out


def _settle_line(db: Session, run: PayrollRun, line: PayrollLine, worker_name: str) -> None:
    """Recompute additions/deductions from manual items and re-apply advance recovery."""
    db.execute(
        delete(PayrollLineItem).where(
            PayrollLineItem.line_id == line.id, PayrollLineItem.auto.is_(True)
        )
    )
    manual = list(db.scalars(select(PayrollLineItem).where(PayrollLineItem.line_id == line.id)))
    additions = sum((i.amount for i in manual if i.type in ("bonus", "allowance")), Decimal("0"))
    deductions = sum((i.amount for i in manual if i.type == "deduction"), Decimal("0"))
    try:
        totals = calc.settle(
            line.base_amount,
            line.overtime_amount,
            additions,
            deductions,
            _outstanding(db, line.worker_id, run.project_id, run.id),
        )
    except calc.NegativeNet as exc:
        raise DomainError(
            f"{worker_name}: {exc}",
            code="PAYROLL_NET_NEGATIVE",
            details={"worker_id": str(line.worker_id)},
        ) from exc
    for advance_id, amount in totals.recoveries:
        db.add(
            PayrollLineItem(
                organization_id=run.organization_id,
                line_id=line.id,
                type=LineItemType.ADVANCE_RECOVERY.value,
                amount=amount,
                advance_id=advance_id,
                auto=True,
                note="Advance recovery",
            )
        )
    line.additions_amount = totals.additions
    line.deductions_amount = totals.deductions
    line.advance_recovery_amount = totals.advance_recovery
    line.net_amount = totals.net


def _generate(db: Session, run: PayrollRun) -> None:
    org = get_org(db, run.organization_id)
    rules = _rules(OrgSettings.from_db(org.settings))
    spans = _workers_in_scope(db, run)
    if not spans:
        raise DomainError(
            "No workers in scope were assigned to this project in the period", code="NO_WORKERS"
        )
    worker_ids = set(spans)

    # Keep manual adjustments across regeneration.
    kept: dict[uuid.UUID, list[PayrollLineItem]] = defaultdict(list)
    for line in db.scalars(select(PayrollLine).where(PayrollLine.run_id == run.id)):
        for it in db.scalars(
            select(PayrollLineItem).where(
                PayrollLineItem.line_id == line.id, PayrollLineItem.auto.is_(False)
            )
        ):
            kept[line.worker_id].append(it)
    snapshots = {
        wid: [(i.type, i.amount, i.note, i.created_by) for i in items]
        for wid, items in kept.items()
    }
    db.execute(delete(PayrollLine).where(PayrollLine.run_id == run.id))
    db.flush()

    attendance = {
        (r.worker_id, r.work_date): r
        for r in db.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.project_id == run.project_id,
                AttendanceRecord.worker_id.in_(worker_ids),
                AttendanceRecord.work_date.between(run.period_start, run.period_end),
            )
        )
    }
    rates: dict[uuid.UUID, list[WorkerWageRate]] = defaultdict(list)
    for r in db.scalars(
        select(WorkerWageRate)
        .where(
            WorkerWageRate.worker_id.in_(worker_ids),
            WorkerWageRate.effective_from <= run.period_end,
        )
        .order_by(WorkerWageRate.effective_from)
    ):
        rates[r.worker_id].append(r)
    names = dict(
        db.execute(select(Worker.id, Worker.full_name).where(Worker.id.in_(worker_ids))).all()
    )

    def rate_on(wid: uuid.UUID, d: date) -> calc.Rate | None:
        found = None
        for r in rates[wid]:
            if r.effective_from <= d:
                found = r
        return calc.Rate(found.wage_type, found.rate) if found else None

    for wid, ranges in spans.items():
        days: list[calc.DayInput] = []
        for start, end in ranges:
            for d in calc.days_between(start, end):
                rec = attendance.get((wid, d))
                days.append(
                    calc.DayInput(
                        day=d,
                        status=rec.status if rec else None,
                        overtime_hours=rec.overtime_hours if rec else Decimal("0"),
                        rate=rate_on(wid, d),
                    )
                )
        lc = calc.calc_line(days, rules)
        line = PayrollLine(
            organization_id=run.organization_id,
            run_id=run.id,
            worker_id=wid,
            project_id=run.project_id,
            period=Range(run.period_start, run.period_end, bounds="[]"),
            wage_type=lc.wage_type,
            days_present=lc.days_present,
            days_half=lc.days_half,
            days_absent=lc.days_absent,
            days_leave=lc.days_leave,
            days_unmarked=lc.days_unmarked,
            overtime_hours=lc.overtime_hours,
            base_amount=lc.base_amount,
            overtime_amount=lc.overtime_amount,
            calc_breakdown=lc.breakdown(),
        )
        db.add(line)
        db.flush()
        for type_, amount, note, created_by in snapshots.get(wid, []):
            db.add(
                PayrollLineItem(
                    organization_id=run.organization_id,
                    line_id=line.id,
                    type=type_,
                    amount=amount,
                    note=note,
                    created_by=created_by,
                )
            )
        db.flush()
        _settle_line(db, run, line, names.get(wid, "Worker"))
    run.generated_at = datetime.now(UTC)
    run.attendance_hash = _attendance_hash(db, run, worker_ids)
    _refresh_totals(db, run)


# ---- commands ---------------------------------------------------------------------
def list_runs(db: Session, user: CurrentUser, project_id: uuid.UUID) -> list[RunOut]:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot access payroll")
    get_project(db, user, project_id)
    stmt = select(PayrollRun).where(
        PayrollRun.organization_id == user.org_id, PayrollRun.project_id == project_id
    )
    if user.role == Role.CONTRACTOR:
        stmt = stmt.where(PayrollRun.contractor_id == user.contractor_id)
    runs = db.scalars(stmt.order_by(PayrollRun.period_start.desc(), PayrollRun.created_at.desc()))
    return [_run_out(db, user, r) for r in runs]


def create_run(
    db: Session, user: CurrentUser, project_id: uuid.UUID, period_date: date, notes: str | None
) -> RunDetail:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot run payroll")
    if user.role == Role.CONTRACTOR:
        get_project(db, user, project_id)
        scope, contractor_id = PayrollScope.CONTRACTOR.value, user.contractor_id
    else:
        get_project(db, user, project_id, write=True)
        scope, contractor_id = PayrollScope.DIRECT.value, None
    settings = OrgSettings.from_db(get_org(db, user.org_id).settings)
    start, end = calc.period_for(period_date, settings.pay_period, settings.week_start)
    clash = db.scalar(
        select(PayrollRun.id).where(
            PayrollRun.project_id == project_id,
            PayrollRun.scope == scope,
            (PayrollRun.contractor_id == contractor_id)
            if contractor_id
            else PayrollRun.contractor_id.is_(None),
            PayrollRun.period_start <= end,
            PayrollRun.period_end >= start,
        )
    )
    if clash:
        raise Conflict(
            "A payroll run already exists for this period",
            code="PAYROLL_OVERLAP",
            details={"run_id": str(clash)},
        )
    run = PayrollRun(
        organization_id=user.org_id,
        project_id=project_id,
        scope=scope,
        contractor_id=contractor_id,
        period_start=start,
        period_end=end,
        notes=notes,
        created_by=user.id,
    )
    db.add(run)
    db.flush()
    try:
        _generate(db, run)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _LINE_CONFLICTS)
    except DomainError:
        db.rollback()
        raise
    db.refresh(run)
    return run_detail(db, user, run)


def get_run(db: Session, user: CurrentUser, run_id: uuid.UUID) -> RunDetail:
    return run_detail(db, user, _run_for(db, user, run_id))


def regenerate(db: Session, user: CurrentUser, run_id: uuid.UUID) -> RunDetail:
    run = _run_for(db, user, run_id, write=True)
    _editable(run)
    try:
        _generate(db, run)
        run.updated_by = user.id
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _LINE_CONFLICTS)
    except DomainError:
        db.rollback()
        raise
    return run_detail(db, user, run)


def delete_run(db: Session, user: CurrentUser, run_id: uuid.UUID) -> None:
    run = _run_for(db, user, run_id, write=True)
    _editable(run)
    db.delete(run)
    db.commit()


def submit_review(db: Session, user: CurrentUser, run_id: uuid.UUID) -> RunDetail:
    run = _run_for(db, user, run_id, write=True)
    if run.status != PayrollStatus.DRAFT.value:
        raise Conflict("Only a draft can be submitted for review", code="INVALID_STATUS")
    run.status = PayrollStatus.REVIEW.value
    run.updated_by = user.id
    db.commit()
    return run_detail(db, user, run)


def _attendance_hash(db: Session, run: PayrollRun, worker_ids: set[uuid.UUID]) -> str:
    """Fingerprint of every attendance fact the run's pay depends on."""
    rows = db.execute(
        select(
            AttendanceRecord.worker_id,
            AttendanceRecord.work_date,
            AttendanceRecord.status,
            AttendanceRecord.overtime_hours,
        )
        .where(
            AttendanceRecord.project_id == run.project_id,
            AttendanceRecord.worker_id.in_(worker_ids),
            AttendanceRecord.work_date.between(run.period_start, run.period_end),
        )
        .order_by(AttendanceRecord.worker_id, AttendanceRecord.work_date)
    ).all()
    digest = hashlib.sha256()
    for wid, d, status, ot in rows:
        digest.update(f"{wid}|{d}|{status}|{ot}\n".encode())
    return digest.hexdigest()


def _attendance_changed_since(db: Session, run: PayrollRun) -> bool:
    if run.attendance_hash is None:
        return True
    worker_ids = set(db.scalars(select(PayrollLine.worker_id).where(PayrollLine.run_id == run.id)))
    return _attendance_hash(db, run, worker_ids) != run.attendance_hash


def finalize(db: Session, user: CurrentUser, run_id: uuid.UUID) -> RunDetail:
    run = _run_for(db, user, run_id, write=True)
    if run.status != PayrollStatus.REVIEW.value:
        raise Conflict("Submit the run for review before finalizing", code="INVALID_STATUS")
    if run.period_end > org_today(db, user.org_id):
        raise DomainError("The pay period has not ended yet", code="PERIOD_NOT_ENDED")
    if _attendance_changed_since(db, run):
        raise Conflict(
            "Attendance changed after this run was generated; regenerate it first",
            code="PAYROLL_STALE",
        )

    lines = list(db.scalars(select(PayrollLine).where(PayrollLine.run_id == run.id)))
    for line in lines:
        db.execute(
            update(AttendanceRecord)
            .where(
                AttendanceRecord.project_id == run.project_id,
                AttendanceRecord.worker_id == line.worker_id,
                AttendanceRecord.work_date.between(run.period_start, run.period_end),
            )
            .values(locked_by_run_id=run.id)
        )
    recoveries = db.execute(
        select(PayrollLineItem.advance_id, func.sum(PayrollLineItem.amount))
        .where(
            PayrollLineItem.line_id.in_([x.id for x in lines]),
            PayrollLineItem.type == LineItemType.ADVANCE_RECOVERY.value,
        )
        .group_by(PayrollLineItem.advance_id)
    ).all()
    for advance_id, amount in recoveries:
        adv = db.get(WorkerAdvance, advance_id)
        if adv is not None:
            adv.recovered_amount = min(adv.amount, adv.recovered_amount + Decimal(amount))
    run.status = PayrollStatus.FINALIZED.value
    run.finalized_at = datetime.now(UTC)
    run.finalized_by = user.id
    _refresh_totals(db, run)
    if run.totals.get("payable_lines", 0) == 0:
        run.status = PayrollStatus.PAID.value
    record_audit(
        db,
        organization_id=user.org_id,
        actor_user_id=user.id,
        entity_type="payroll_run",
        entity_id=run.id,
        action="finalize",
        after={"net": run.totals.get("net"), "workers": run.totals.get("workers")},
    )
    db.commit()
    return run_detail(db, user, run)


def _line_for(db: Session, user: CurrentUser, line_id: uuid.UUID) -> tuple[PayrollRun, PayrollLine]:
    line = db.scalar(
        select(PayrollLine).where(
            PayrollLine.id == line_id, PayrollLine.organization_id == user.org_id
        )
    )
    if line is None:
        raise NotFound("Payroll line not found")
    run = _run_for(db, user, line.run_id, write=True)
    return run, line


def add_item(db: Session, user: CurrentUser, line_id: uuid.UUID, data: ItemCreate) -> RunDetail:
    run, line = _line_for(db, user, line_id)
    _editable(run)
    db.add(
        PayrollLineItem(
            organization_id=user.org_id,
            line_id=line.id,
            type=data.type,
            amount=data.amount,
            note=data.note,
            created_by=user.id,
        )
    )
    db.flush()
    name = db.scalar(select(Worker.full_name).where(Worker.id == line.worker_id)) or "Worker"
    try:
        _settle_line(db, run, line, name)
    except DomainError:
        db.rollback()  # never leave a half-applied adjustment in the session
        raise
    _refresh_totals(db, run)
    db.commit()
    return run_detail(db, user, run)


def delete_item(db: Session, user: CurrentUser, item_id: uuid.UUID) -> RunDetail:
    item = db.scalar(
        select(PayrollLineItem).where(
            PayrollLineItem.id == item_id, PayrollLineItem.organization_id == user.org_id
        )
    )
    if item is None:
        raise NotFound("Item not found")
    if item.auto:
        raise DomainError("Advance recovery is calculated automatically", code="ITEM_AUTO")
    run, line = _line_for(db, user, item.line_id)
    _editable(run)
    db.delete(item)
    db.flush()
    name = db.scalar(select(Worker.full_name).where(Worker.id == line.worker_id)) or "Worker"
    try:
        _settle_line(db, run, line, name)
    except DomainError:
        db.rollback()  # never leave a half-applied adjustment in the session
        raise
    _refresh_totals(db, run)
    db.commit()
    return run_detail(db, user, run)


def mark_paid(db: Session, user: CurrentUser, line_id: uuid.UUID, data: MarkPaid) -> RunDetail:
    run, line = _line_for(db, user, line_id)
    if run.status not in _FINAL:
        raise Conflict("Finalize the run before recording payments", code="RUN_NOT_FINALIZED")
    if line.net_amount <= 0:
        raise DomainError("Nothing to pay on this line", code="NOTHING_TO_PAY")
    if line.paid_on is not None:
        raise Conflict("Already marked as paid", code="ALREADY_PAID")
    if data.paid_on < run.period_end:
        raise DomainError("Payment date cannot be before the period ends", code="INVALID_DATES")
    line.paid_on = data.paid_on
    line.payment_method = data.method.value
    line.payment_reference = data.reference
    _refresh_totals(db, run)
    if run.totals["paid_lines"] == run.totals["payable_lines"]:
        run.status = PayrollStatus.PAID.value
    record_audit(
        db,
        organization_id=user.org_id,
        actor_user_id=user.id,
        entity_type="payroll_line",
        entity_id=line.id,
        action="mark_paid",
        after={
            "amount": str(line.net_amount),
            "paid_on": str(data.paid_on),
            "method": data.method.value,
        },
    )
    db.commit()
    return run_detail(db, user, run)


# ---- advances ---------------------------------------------------------------------
def _advance_out(a: WorkerAdvance) -> AdvanceOut:
    return AdvanceOut(
        id=a.id,
        worker_id=a.worker_id,
        project_id=a.project_id,
        given_on=a.given_on,
        amount=a.amount,
        recovered_amount=a.recovered_amount,
        remaining=a.amount - a.recovered_amount,
        note=a.note,
        created_at=a.created_at,
    )


def _worker_payroll_owner(db: Session, user: CurrentUser, worker_id: uuid.UUID) -> Worker:
    """The party who runs this worker's payroll may manage their advances (P3)."""
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot access payroll")
    w = db.scalar(
        select(Worker).where(
            Worker.id == worker_id,
            Worker.organization_id == user.org_id,
            Worker.archived_at.is_(None),
        )
    )
    if w is None:
        raise NotFound("Worker not found")
    if user.role == Role.CONTRACTOR:
        if w.contractor_id != user.contractor_id:
            raise NotFound("Worker not found")
    elif w.contractor_id is not None:
        raise Forbidden("Advances for a contractor's worker are recorded by the contractor")
    return w


def list_advances(db: Session, user: CurrentUser, worker_id: uuid.UUID) -> list[AdvanceOut]:
    _worker_payroll_owner(db, user, worker_id)
    rows = db.scalars(
        select(WorkerAdvance)
        .where(WorkerAdvance.worker_id == worker_id, WorkerAdvance.archived_at.is_(None))
        .order_by(WorkerAdvance.given_on.desc())
    )
    return [_advance_out(a) for a in rows]


def create_advance(
    db: Session, user: CurrentUser, worker_id: uuid.UUID, data: AdvanceCreate
) -> AdvanceOut:
    _worker_payroll_owner(db, user, worker_id)
    if user.role == Role.CONTRACTOR:
        get_project(db, user, data.project_id)
    else:
        get_project(db, user, data.project_id, write=True)
    if data.given_on > org_today(db, user.org_id):
        raise DomainError("Advance date cannot be in the future", code="FUTURE_DATE")
    adv = WorkerAdvance(
        organization_id=user.org_id,
        worker_id=worker_id,
        project_id=data.project_id,
        given_on=data.given_on,
        amount=data.amount,
        note=data.note,
        created_by=user.id,
    )
    db.add(adv)
    db.flush()
    record_audit(
        db,
        organization_id=user.org_id,
        actor_user_id=user.id,
        entity_type="worker_advance",
        entity_id=adv.id,
        action="create",
        after={"amount": str(data.amount), "given_on": str(data.given_on)},
    )
    db.commit()
    db.refresh(adv)
    return _advance_out(adv)
