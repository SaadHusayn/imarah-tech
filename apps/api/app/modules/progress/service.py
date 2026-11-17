"""Task progress (PRG-01…03, 06) and daily progress reports (PRG-04, 05, 07).

Current task % = the update with the latest effective_date (ties: newest). Backdating is
allowed (any past date from project start), flagged as late, and warned about when it
contradicts a later update.
"""

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.common.audit import record_audit
from app.common.enums import DprStatus, FileKind, Role, TaskStatus
from app.core.errors import Conflict, DomainError, Forbidden, NotFound
from app.core.storage import Storage
from app.modules.attendance.models import AttendanceRecord
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contract, Contractor
from app.modules.files.service import save_upload
from app.modules.materials.models import Material, MaterialTransaction
from app.modules.orgs.service import org_today
from app.modules.progress.models import (
    DailyReport,
    DprIssue,
    DprPhoto,
    ProgressUpdate,
    ProgressUpdatePhoto,
)
from app.modules.progress.schemas import (
    DprListItem,
    DprOut,
    DprPhotoOut,
    DprSave,
    IssueIn,
    Manpower,
    ManpowerGroup,
    MaterialUsed,
    MilestoneProgress,
    ProgressCreate,
    ProgressCreated,
    ProgressOut,
    ProjectProgress,
    TaskProgress,
)
from app.modules.projects.access import get_project
from app.modules.projects.models import Milestone, Project, Task
from app.modules.users.models import User
from app.modules.workforce.models import Worker

PCT = Decimal("0.1")
TRADE_LABEL = {
    "mason": "Mason",
    "carpenter": "Carpenter",
    "electrician": "Electrician",
    "plumber": "Plumber",
    "steel_fixer": "Steel fixer",
    "labourer": "Labourer",
    "helper": "Helper",
    "other": "Other",
}


def _managers(user: CurrentUser) -> None:
    if user.role not in (Role.ORG_ADMIN, Role.SITE_MANAGER):
        raise Forbidden("Only admins and site managers record progress")


def _check_day(project: Project, day: date, today: date) -> None:
    if day > today:
        raise DomainError("Date cannot be in the future", code="FUTURE_DATE")
    if day < project.start_date:
        raise DomainError("Date is before the project start", code="BEFORE_PROJECT_START")


# ---- progress updates -------------------------------------------------------------
def _progress_out(db: Session, u: ProgressUpdate) -> ProgressOut:
    task = db.get(Task, u.task_id)
    author = db.get(User, u.created_by) if u.created_by else None
    photos = list(
        db.scalars(select(ProgressUpdatePhoto.file_id).where(ProgressUpdatePhoto.update_id == u.id))
    )
    return ProgressOut(
        id=u.id,
        task_id=u.task_id,
        task_name=task.name if task else "",
        previous_pct=u.previous_pct,
        new_pct=u.new_pct,
        effective_date=u.effective_date,
        note=u.note,
        is_late=u.is_late,
        photo_file_ids=photos,
        created_at=u.created_at,
        created_by=u.created_by,
        created_by_name=author.full_name if author else None,
    )


def _refresh_task(db: Session, task: Task) -> None:
    """Re-derive cached %, status and actual dates from the update history."""
    latest = db.scalar(
        select(ProgressUpdate)
        .where(ProgressUpdate.task_id == task.id)
        .order_by(ProgressUpdate.effective_date.desc(), ProgressUpdate.created_at.desc())
        .limit(1)
    )
    pct = latest.new_pct if latest else Decimal("0")
    task.progress_pct = pct
    if pct >= 100:
        task.status = TaskStatus.DONE.value
    elif pct > 0 and task.status in (TaskStatus.NOT_STARTED.value, TaskStatus.DONE.value):
        task.status = TaskStatus.IN_PROGRESS.value
    elif pct == 0 and task.status == TaskStatus.DONE.value:
        task.status = TaskStatus.NOT_STARTED.value
    first_started = db.scalar(
        select(func.min(ProgressUpdate.effective_date)).where(
            ProgressUpdate.task_id == task.id, ProgressUpdate.new_pct > 0
        )
    )
    task.actual_start = first_started
    task.actual_end = (
        db.scalar(
            select(func.min(ProgressUpdate.effective_date)).where(
                ProgressUpdate.task_id == task.id, ProgressUpdate.new_pct >= 100
            )
        )
        if pct >= 100
        else None
    )


def add_progress(
    db: Session, user: CurrentUser, task_id: uuid.UUID, data: ProgressCreate
) -> ProgressCreated:
    _managers(user)
    task = db.scalar(
        select(Task).where(
            Task.id == task_id, Task.organization_id == user.org_id, Task.archived_at.is_(None)
        )
    )
    if task is None:
        raise NotFound("Task not found")
    project = get_project(db, user, task.project_id, write=True)
    today = org_today(db, user.org_id)
    _check_day(project, data.effective_date, today)

    # % in force on that date, and the next later update (for contradiction checks)
    before = db.scalar(
        select(ProgressUpdate.new_pct)
        .where(
            ProgressUpdate.task_id == task.id, ProgressUpdate.effective_date <= data.effective_date
        )
        .order_by(ProgressUpdate.effective_date.desc(), ProgressUpdate.created_at.desc())
        .limit(1)
    )
    later = db.scalar(
        select(ProgressUpdate)
        .where(
            ProgressUpdate.task_id == task.id, ProgressUpdate.effective_date > data.effective_date
        )
        .order_by(ProgressUpdate.effective_date)
        .limit(1)
    )
    warning = None
    if later is not None and data.new_pct > later.new_pct:
        warning = (
            f"A later update on {later.effective_date} says {later.new_pct}% — "
            f"lower than {data.new_pct}%. "
            "The later update still decides the current %."
        )
    u = ProgressUpdate(
        organization_id=user.org_id,
        project_id=task.project_id,
        task_id=task.id,
        previous_pct=before if before is not None else Decimal("0.00"),
        new_pct=data.new_pct,
        effective_date=data.effective_date,
        note=(data.note or "").strip() or None,
        is_late=data.effective_date < today,
        created_by=user.id,
    )
    db.add(u)
    db.flush()
    _refresh_task(db, task)
    db.commit()
    return ProgressCreated(update=_progress_out(db, u), warning=warning)


def add_progress_photo(
    db: Session, storage: Storage, user: CurrentUser, update_id: uuid.UUID, upload: UploadFile
) -> ProgressOut:
    _managers(user)
    u = db.scalar(
        select(ProgressUpdate).where(
            ProgressUpdate.id == update_id, ProgressUpdate.organization_id == user.org_id
        )
    )
    if u is None:
        raise NotFound("Progress update not found")
    get_project(db, user, u.project_id, write=True)
    f = save_upload(
        db,
        storage,
        organization_id=user.org_id,
        kind=FileKind.PROGRESS_PHOTO,
        upload=upload,
        uploaded_by=user.id,
    )
    db.add(ProgressUpdatePhoto(organization_id=user.org_id, update_id=u.id, file_id=f.id))
    db.commit()
    return _progress_out(db, u)


def list_task_progress(db: Session, user: CurrentUser, task_id: uuid.UUID) -> list[ProgressOut]:
    task = db.scalar(select(Task).where(Task.id == task_id, Task.organization_id == user.org_id))
    if task is None:
        raise NotFound("Task not found")
    get_project(db, user, task.project_id)
    if user.role == Role.CONTRACTOR:
        c = db.get(Contract, task.contract_id) if task.contract_id else None
        if c is None or c.contractor_id != user.contractor_id:
            raise NotFound("Task not found")
    rows = db.scalars(
        select(ProgressUpdate)
        .where(ProgressUpdate.task_id == task_id)
        .order_by(ProgressUpdate.effective_date.desc(), ProgressUpdate.created_at.desc())
    )
    return [_progress_out(db, u) for u in rows]


# ---- rollup -------------------------------------------------------------------------
def _weighted(pairs: list[tuple[Decimal, Decimal]]) -> Decimal:
    total = sum((w for w, _ in pairs), Decimal("0"))
    if total == 0:
        return Decimal("0")
    return (sum((w * p for w, p in pairs), Decimal("0")) / total).quantize(PCT, ROUND_HALF_UP)


def project_progress(db: Session, user: CurrentUser, project_id: uuid.UUID) -> ProjectProgress:
    project = get_project(db, user, project_id)
    today = org_today(db, user.org_id)
    milestones = list(
        db.scalars(
            select(Milestone)
            .where(Milestone.project_id == project_id, Milestone.archived_at.is_(None))
            .order_by(
                Milestone.sort_order, Milestone.planned_start.nulls_last(), Milestone.created_at
            )
        )
    )
    tasks_by_ms: dict[uuid.UUID, list[Task]] = defaultdict(list)
    for t in db.scalars(
        select(Task)
        .where(Task.project_id == project_id, Task.archived_at.is_(None))
        .order_by(Task.sort_order, Task.planned_start.nulls_last(), Task.created_at)
    ):
        tasks_by_ms[t.milestone_id].append(t)
    last = dict(
        db.execute(
            select(ProgressUpdate.task_id, func.max(ProgressUpdate.effective_date))
            .where(ProgressUpdate.project_id == project_id)
            .group_by(ProgressUpdate.task_id)
        ).all()
    )
    out_ms: list[MilestoneProgress] = []
    overdue = 0
    for m in milestones:
        tps = []
        for t in tasks_by_ms[m.id]:
            is_overdue = bool(
                t.planned_end and t.planned_end < today and t.status != TaskStatus.DONE.value
            )
            overdue += is_overdue
            tps.append(
                TaskProgress(
                    id=t.id,
                    name=t.name,
                    weight=t.weight,
                    progress_pct=t.progress_pct,
                    status=TaskStatus(t.status),
                    planned_end=t.planned_end,
                    is_overdue=is_overdue,
                    last_update=last.get(t.id),
                )
            )
        if tps:
            pct = _weighted([(t.weight, t.progress_pct) for t in tps])
        else:
            pct = Decimal("100") if m.status == "done" else Decimal("0")
        out_ms.append(
            MilestoneProgress(
                id=m.id, name=m.name, weight_pct=m.weight_pct, progress_pct=pct, tasks=tps
            )
        )
    project_pct = _weighted([(m.weight_pct, m.progress_pct) for m in out_ms])
    span = (project.expected_end_date - project.start_date).days
    elapsed = (today - project.start_date).days
    time_pct = (
        min(Decimal("100"), max(Decimal("0"), Decimal(elapsed) / Decimal(span) * 100)).quantize(
            PCT, ROUND_HALF_UP
        )
        if span > 0
        else Decimal("100")
    )
    return ProjectProgress(
        project_id=project_id,
        progress_pct=project_pct,
        time_elapsed_pct=time_pct,
        on_track=project_pct >= time_pct - 5,  # BR-PRG-2, 5-point tolerance
        overdue_tasks=overdue,
        milestones=out_ms,
    )


# ---- DPR ----------------------------------------------------------------------------
def _manpower(db: Session, project_id: uuid.UUID, day: date) -> Manpower:
    rows = db.execute(
        select(AttendanceRecord.status, Worker.trade, Contractor.name)
        .join(Worker, Worker.id == AttendanceRecord.worker_id)
        .outerjoin(Contractor, Contractor.id == Worker.contractor_id)
        .where(AttendanceRecord.project_id == project_id, AttendanceRecord.work_date == day)
    ).all()
    by_trade: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_emp: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    counts: dict[str, int] = defaultdict(int)
    for status, trade, contractor in rows:
        counts[status] += 1
        if status in ("present", "half_day"):
            i = 0 if status == "present" else 1
            by_trade[TRADE_LABEL.get(trade, trade)][i] += 1
            by_emp[contractor or "Direct hires"][i] += 1

    def groups(d: dict[str, list[int]]) -> list[ManpowerGroup]:
        return [
            ManpowerGroup(label=k, present=v[0], half_day=v[1])
            for k, v in sorted(d.items(), key=lambda kv: -sum(kv[1]))
        ]

    return Manpower(
        total_present=counts["present"],
        total_half_day=counts["half_day"],
        absent=counts["absent"],
        leave=counts["leave"],
        by_trade=groups(by_trade),
        by_employer=groups(by_emp),
    )


def _materials_used(db: Session, project_id: uuid.UUID, day: date) -> list[MaterialUsed]:
    rows = db.execute(
        select(Material.id, Material.name, Material.unit, func.sum(MaterialTransaction.quantity))
        .join(Material, Material.id == MaterialTransaction.material_id)
        .where(
            MaterialTransaction.project_id == project_id,
            MaterialTransaction.txn_date == day,
            MaterialTransaction.type == "consumed",
        )
        .group_by(Material.id, Material.name, Material.unit)
        .order_by(Material.name)
    ).all()
    return [MaterialUsed(material_id=i, name=n, unit=u, quantity=q) for i, n, u, q in rows]


def _dpr_row(db: Session, project_id: uuid.UUID, day: date) -> DailyReport | None:
    return db.scalar(
        select(DailyReport).where(
            DailyReport.project_id == project_id, DailyReport.report_date == day
        )
    )


def get_dpr(db: Session, user: CurrentUser, project_id: uuid.UUID, day: date) -> DprOut:
    project = get_project(db, user, project_id)
    today = org_today(db, user.org_id)
    r = _dpr_row(db, project_id, day)
    submitted = r is not None and r.status == DprStatus.SUBMITTED.value
    # Submitted reports show their frozen snapshot; drafts show live data.
    manpower = (
        Manpower.model_validate(r.manpower)
        if submitted and r is not None and r.manpower
        else _manpower(db, project_id, day)
    )
    materials = (
        [MaterialUsed.model_validate(x) for x in r.materials_used]
        if submitted and r is not None
        else _materials_used(db, project_id, day)
    )
    updates = db.scalars(
        select(ProgressUpdate)
        .where(ProgressUpdate.project_id == project_id, ProgressUpdate.effective_date == day)
        .order_by(ProgressUpdate.created_at)
    )
    issues = (
        [
            IssueIn(category=i.category, description=i.description)
            for i in db.scalars(select(DprIssue).where(DprIssue.daily_report_id == r.id))
        ]
        if r
        else []
    )
    photos = (
        [
            DprPhotoOut(file_id=p.file_id, caption=p.caption)
            for p in db.scalars(select(DprPhoto).where(DprPhoto.daily_report_id == r.id))
        ]
        if r
        else []
    )
    can_write = user.role in (Role.ORG_ADMIN, Role.SITE_MANAGER)
    return DprOut(
        id=r.id if r else None,
        project_id=project_id,
        report_date=day,
        status=r.status if r else None,
        summary=r.summary if r else None,
        weather=r.weather if r else None,
        issues=issues,
        manpower=manpower,
        materials_used=materials,
        task_updates=[_progress_out(db, u) for u in updates],
        photos=photos,
        is_late=r.is_late if r else day < today,
        submitted_at=r.submitted_at if r else None,
        reopen_reason=r.reopen_reason if r else None,
        editable=can_write and not submitted and project.start_date <= day <= today,
    )


def save_dpr(
    db: Session, user: CurrentUser, project_id: uuid.UUID, day: date, data: DprSave
) -> DprOut:
    _managers(user)
    project = get_project(db, user, project_id, write=True)
    today = org_today(db, user.org_id)
    _check_day(project, day, today)
    r = _dpr_row(db, project_id, day)
    if r is not None and r.status == DprStatus.SUBMITTED.value:
        raise Conflict("Report is submitted and locked", code="DPR_LOCKED")
    if r is None:
        r = DailyReport(
            organization_id=user.org_id,
            project_id=project_id,
            report_date=day,
            is_late=day < today,
            created_by=user.id,
        )
        db.add(r)
        db.flush()
    r.summary = (data.summary or "").strip() or None
    r.weather = data.weather.value if data.weather else None
    r.updated_by = user.id
    db.execute(delete(DprIssue).where(DprIssue.daily_report_id == r.id))
    for i in data.issues:
        db.add(
            DprIssue(
                organization_id=user.org_id,
                daily_report_id=r.id,
                category=i.category.value,
                description=i.description.strip(),
            )
        )
    db.commit()
    return get_dpr(db, user, project_id, day)


def _dpr_for(db: Session, user: CurrentUser, dpr_id: uuid.UUID) -> DailyReport:
    r = db.scalar(
        select(DailyReport).where(
            DailyReport.id == dpr_id, DailyReport.organization_id == user.org_id
        )
    )
    if r is None:
        raise NotFound("Report not found")
    return r


def submit_dpr(db: Session, user: CurrentUser, dpr_id: uuid.UUID) -> DprOut:
    _managers(user)
    r = _dpr_for(db, user, dpr_id)
    get_project(db, user, r.project_id, write=True)
    if r.status == DprStatus.SUBMITTED.value:
        raise Conflict("Already submitted", code="DPR_LOCKED")
    if not r.summary:
        raise DomainError("Write a short summary before submitting", code="SUMMARY_REQUIRED")
    r.manpower = _manpower(db, r.project_id, r.report_date).model_dump(mode="json")
    r.materials_used = [
        m.model_dump(mode="json") for m in _materials_used(db, r.project_id, r.report_date)
    ]
    r.status = DprStatus.SUBMITTED.value
    r.submitted_at = datetime.now(UTC)
    r.submitted_by = user.id
    db.commit()
    return get_dpr(db, user, r.project_id, r.report_date)


def reopen_dpr(db: Session, user: CurrentUser, dpr_id: uuid.UUID, reason: str) -> DprOut:
    if user.role != Role.ORG_ADMIN:
        raise Forbidden("Only an admin can reopen a submitted report")
    r = _dpr_for(db, user, dpr_id)
    get_project(db, user, r.project_id, write=True)
    if r.status != DprStatus.SUBMITTED.value:
        raise Conflict("Report is not submitted", code="INVALID_STATUS")
    r.status = DprStatus.DRAFT.value
    r.reopened_at = datetime.now(UTC)
    r.reopened_by = user.id
    r.reopen_reason = reason.strip()
    record_audit(
        db,
        organization_id=user.org_id,
        actor_user_id=user.id,
        entity_type="daily_report",
        entity_id=r.id,
        action="reopen",
        reason=reason.strip(),
    )
    db.commit()
    return get_dpr(db, user, r.project_id, r.report_date)


def add_dpr_photo(
    db: Session,
    storage: Storage,
    user: CurrentUser,
    dpr_id: uuid.UUID,
    upload: UploadFile,
    caption: str | None,
) -> DprOut:
    _managers(user)
    r = _dpr_for(db, user, dpr_id)
    get_project(db, user, r.project_id, write=True)
    if r.status == DprStatus.SUBMITTED.value:
        raise Conflict("Report is submitted and locked", code="DPR_LOCKED")
    f = save_upload(
        db,
        storage,
        organization_id=user.org_id,
        kind=FileKind.DPR_PHOTO,
        upload=upload,
        uploaded_by=user.id,
    )
    db.add(
        DprPhoto(
            organization_id=user.org_id,
            daily_report_id=r.id,
            file_id=f.id,
            caption=(caption or "").strip() or None,
        )
    )
    db.commit()
    return get_dpr(db, user, r.project_id, r.report_date)


def list_dprs(
    db: Session, user: CurrentUser, project_id: uuid.UUID, start: date, end: date
) -> list[DprListItem]:
    """Days with a report, plus 'missing' days (attendance saved but no report — PRG-07)."""
    project = get_project(db, user, project_id)
    today = org_today(db, user.org_id)
    end = min(end, today)
    start = max(start, project.start_date)
    if end < start:
        return []
    if (end - start) > timedelta(days=92):
        raise DomainError("Range is limited to 92 days", code="RANGE_TOO_LONG")
    reports = {
        r.report_date: r
        for r in db.scalars(
            select(DailyReport).where(
                DailyReport.project_id == project_id, DailyReport.report_date.between(start, end)
            )
        )
    }
    issues = dict(
        db.execute(
            select(DprIssue.daily_report_id, func.count())
            .where(DprIssue.daily_report_id.in_([r.id for r in reports.values()]))
            .group_by(DprIssue.daily_report_id)
        ).all()
    )
    heads = dict(
        db.execute(
            select(AttendanceRecord.work_date, func.count())
            .where(
                AttendanceRecord.project_id == project_id,
                AttendanceRecord.work_date.between(start, end),
                AttendanceRecord.status.in_(["present", "half_day"]),
            )
            .group_by(AttendanceRecord.work_date)
        ).all()
    )
    days = sorted(set(reports) | set(heads), reverse=True)
    return [
        DprListItem(
            report_date=d,
            status=reports[d].status if d in reports else None,
            id=reports[d].id if d in reports else None,
            is_late=reports[d].is_late if d in reports else False,
            issues=issues.get(reports[d].id, 0) if d in reports else 0,
            headcount=heads.get(d, 0),
        )
        for d in days
    ]
