"""Read-only aggregate queries shared by dashboards and reports (03-architecture §4.4:
read-heavy reports may use dedicated queries). Nothing here writes."""

import math
import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common.enums import PayrollScope, PayrollStatus
from app.modules.attendance.models import AttendanceRecord
from app.modules.contractors.models import Contract, ContractorPayment
from app.modules.payroll.models import PayrollLine, PayrollRun
from app.modules.progress.models import ProgressUpdate
from app.modules.projects.models import Milestone, Project, Task
from app.modules.reports.schemas import CostBreakdown, DayCounts, ProgressPoint, TodayAttendance
from app.modules.workforce.models import Worker, WorkerAssignment

PCT = Decimal("0.01")
ZERO = Decimal(0)


def pct(num: Decimal, den: Decimal) -> Decimal | None:
    return (num / den * 100).quantize(PCT, ROUND_HALF_UP) if den else None


# ---- money ------------------------------------------------------------------------------
def cost_breakdown(db: Session, project: Project, material_cost: Decimal) -> CostBreakdown:
    labour = db.scalar(
        select(
            func.coalesce(func.sum(PayrollLine.net_amount + PayrollLine.advance_recovery_amount), 0)
        )
        .join(PayrollRun, PayrollRun.id == PayrollLine.run_id)
        .where(
            PayrollRun.project_id == project.id,
            PayrollRun.scope == PayrollScope.DIRECT.value,
            PayrollRun.status.in_([PayrollStatus.FINALIZED.value, PayrollStatus.PAID.value]),
        )
    )
    contractors = db.scalar(
        select(func.coalesce(func.sum(ContractorPayment.amount), 0))
        .join(Contract, Contract.id == ContractorPayment.contract_id)
        .where(Contract.project_id == project.id, ContractorPayment.archived_at.is_(None))
    )
    labour, contractors = Decimal(labour or 0), Decimal(contractors or 0)
    total = labour + contractors + material_cost
    return CostBreakdown(
        budget=project.budget,
        labour=labour,
        contractors=contractors,
        materials=material_cost,
        total=total,
        pct_of_budget=pct(total, project.budget),
    )


# ---- attendance -------------------------------------------------------------------------
def _worker_filter(stmt: Any, contractor_id: uuid.UUID | None) -> Any:
    if contractor_id is not None:
        stmt = stmt.join(Worker, Worker.id == AttendanceRecord.worker_id).where(
            Worker.contractor_id == contractor_id
        )
    return stmt


def day_counts(
    db: Session,
    org_id: uuid.UUID,
    project_ids: Iterable[uuid.UUID] | None,
    start: date,
    end: date,
    contractor_id: uuid.UUID | None = None,
) -> list[DayCounts]:
    """Status counts per day (every day of the range, zero-filled)."""
    stmt = select(AttendanceRecord.work_date, AttendanceRecord.status, func.count()).where(
        AttendanceRecord.organization_id == org_id,
        AttendanceRecord.work_date.between(start, end),
    )
    if project_ids is not None:
        stmt = stmt.where(AttendanceRecord.project_id.in_(list(project_ids)))
    stmt = _worker_filter(stmt, contractor_id).group_by(
        AttendanceRecord.work_date, AttendanceRecord.status
    )
    by_day: dict[date, DayCounts] = {}
    d = start
    while d <= end:
        by_day[d] = DayCounts(day=d)
        d += timedelta(days=1)
    for day, status, n in db.execute(stmt).all():
        setattr(by_day[day], status, n)
    return list(by_day.values())


def assigned_on(
    db: Session,
    org_id: uuid.UUID,
    project_ids: Iterable[uuid.UUID] | None,
    day: date,
    contractor_id: uuid.UUID | None = None,
) -> dict[uuid.UUID, int]:
    """Active workers assigned per project on ``day``."""
    stmt = (
        select(WorkerAssignment.project_id, func.count(func.distinct(WorkerAssignment.worker_id)))
        .join(Worker, Worker.id == WorkerAssignment.worker_id)
        .where(
            WorkerAssignment.organization_id == org_id,
            WorkerAssignment.start_date <= day,
            or_(WorkerAssignment.end_date.is_(None), WorkerAssignment.end_date >= day),
            Worker.archived_at.is_(None),
        )
        .group_by(WorkerAssignment.project_id)
    )
    if project_ids is not None:
        stmt = stmt.where(WorkerAssignment.project_id.in_(list(project_ids)))
    if contractor_id is not None:
        stmt = stmt.where(Worker.contractor_id == contractor_id)
    return {pid: n for pid, n in db.execute(stmt).all()}


def today_attendance(
    db: Session,
    org_id: uuid.UUID,
    project_id: uuid.UUID,
    day: date,
    contractor_id: uuid.UUID | None = None,
) -> TodayAttendance:
    assigned = assigned_on(db, org_id, [project_id], day, contractor_id).get(project_id, 0)
    c = day_counts(db, org_id, [project_id], day, day, contractor_id)[0]
    marked = c.present + c.half_day + c.absent + c.leave
    return TodayAttendance(
        assigned=assigned,
        present=c.present,
        half_day=c.half_day,
        absent=c.absent,
        leave=c.leave,
        unmarked=max(0, assigned - marked),
    )


# ---- progress over time ----------------------------------------------------------------------
def _planned(project: Project, d: date) -> Decimal:
    span = (project.expected_end_date - project.start_date).days
    if span <= 0:
        return Decimal(100)
    v = Decimal((d - project.start_date).days) / Decimal(span) * 100
    return min(Decimal(100), max(ZERO, v)).quantize(PCT, ROUND_HALF_UP)


def _weighted(pairs: list[tuple[Decimal, Decimal]]) -> Decimal:
    total = sum((w for w, _ in pairs), ZERO)
    if total == 0:
        return ZERO
    return (sum((w * p for w, p in pairs), ZERO) / total).quantize(PCT, ROUND_HALF_UP)


def sample_days(start: date, end: date, max_points: int = 40) -> list[date]:
    if end < start:
        return []
    span = (end - start).days
    step = max(1, math.ceil(span / max_points)) if span else 1
    days = [start + timedelta(days=i) for i in range(0, span + 1, step)]
    if days[-1] != end:
        days.append(end)
    return days


def progress_series(db: Session, project: Project, days: list[date]) -> list[ProgressPoint]:
    """Replays progress updates: a task's % on day d is the update with the latest
    effective date ≤ d (same rule as the live figure, D-048)."""
    milestones = list(
        db.scalars(
            select(Milestone).where(
                Milestone.project_id == project.id, Milestone.archived_at.is_(None)
            )
        )
    )
    tasks: dict[uuid.UUID, list[Task]] = defaultdict(list)
    for t in db.scalars(
        select(Task).where(Task.project_id == project.id, Task.archived_at.is_(None))
    ):
        tasks[t.milestone_id].append(t)
    history: dict[uuid.UUID, list[tuple[date, Decimal]]] = defaultdict(list)
    for u in db.scalars(
        select(ProgressUpdate)
        .where(ProgressUpdate.project_id == project.id)
        .order_by(ProgressUpdate.effective_date, ProgressUpdate.created_at)
    ):
        history[u.task_id].append((u.effective_date, u.new_pct))

    def task_pct(task_id: uuid.UUID, d: date) -> Decimal:
        val = ZERO
        for eff, p in history.get(task_id, []):
            if eff > d:
                break
            val = p
        return val

    out = []
    for d in days:
        ms_pairs = []
        for m in milestones:
            ts = tasks.get(m.id, [])
            if ts:
                mp = _weighted([(t.weight, task_pct(t.id, d)) for t in ts])
            else:
                mp = Decimal(100) if m.status == "done" and (m.actual_end or d) <= d else ZERO
            ms_pairs.append((m.weight_pct, mp))
        out.append(
            ProgressPoint(day=d, progress_pct=_weighted(ms_pairs), planned_pct=_planned(project, d))
        )
    return out
