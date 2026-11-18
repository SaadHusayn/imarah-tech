"""Dashboards (DSH-01…03), project overview (DSH-02) and reports R1–R9 (D-027).

Everything is read-only and reuses the owning modules' services where they exist, so scoping
rules (CT = own crew, VW = no personal/financial data) stay in one place.
"""

import uuid
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.common.enums import (
    MaterialTxnType,
    PolicyStatus,
    ProjectStatus,
    Role,
    TaskStatus,
    ViolationStatus,
)
from app.core.errors import DomainError, Forbidden
from app.core.pagination import PageParams
from app.core.storage import Storage
from app.modules.attendance.models import AttendanceRecord
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contractor
from app.modules.contractors.service import list_contracts, list_payments
from app.modules.insurance.models import InsurancePolicy
from app.modules.insurance.service import _window, list_policies, status_of, uninsured_workers
from app.modules.materials.models import MaterialTransaction
from app.modules.materials.service import stock_view
from app.modules.notifications.schemas import NotificationOut
from app.modules.notifications.service import list_notifications
from app.modules.orgs.service import org_today
from app.modules.progress.models import DailyReport, DprIssue, ProgressUpdate
from app.modules.progress.service import project_progress
from app.modules.projects.access import get_project, project_ids_for
from app.modules.projects.models import Milestone, Project, Task
from app.modules.reports import calc
from app.modules.reports.schemas import (
    AttendanceReport,
    AttendanceWorkerRow,
    Dashboard,
    DayCounts,
    ExpiringPolicy,
    InsuranceReport,
    LedgerContract,
    LedgerPayment,
    LedgerReport,
    LowStockItem,
    MaterialsReport,
    MaterialsReportRow,
    OverviewProgress,
    OverviewSafety,
    PeriodMovement,
    ProgressReport,
    ProgressReportUpdate,
    ProjectCard,
    ProjectOverview,
    ProjectSummary,
    SafetyReport,
    Tile,
    UninsuredRow,
)
from app.modules.safety.models import SafetyViolation
from app.modules.safety.schemas import CountRow
from app.modules.safety.service import list_violations, summary
from app.modules.users.models import User
from app.modules.workforce.models import Worker, WorkerAssignment

TREND_DAYS = 14
SAFETY_DAYS = 30
MAX_REPORT_DAYS = 366
MAX_ATTENDANCE_DAYS = 62
CODE = {"present": "P", "half_day": "H", "absent": "A", "leave": "L"}
OPEN = (ViolationStatus.OPEN.value, ViolationStatus.ACKNOWLEDGED.value)
_LIVE = (ProjectStatus.ACTIVE, ProjectStatus.PLANNING)
ISSUE_LABELS = {
    "material_shortage": "Material shortage",
    "labour_shortage": "Labour shortage",
    "weather": "Weather",
    "design_change": "Design change",
    "equipment": "Equipment",
    "safety": "Safety",
    "other": "Other",
}
VIOLATION_LABEL = {
    "no_helmet": "No helmet",
    "no_vest": "No vest",
    "no_boots": "No boots",
    "no_gloves": "No gloves",
    "no_mask": "No mask",
    "no_harness": "No harness",
}


def _sees_money(user: CurrentUser) -> bool:
    return user.role in (Role.ORG_ADMIN, Role.SITE_MANAGER)


def _crew(user: CurrentUser) -> uuid.UUID | None:
    """Contractor users only ever see their own crew."""
    return user.contractor_id if user.role == Role.CONTRACTOR else None


def _range(start: date, end: date, limit: int = MAX_REPORT_DAYS) -> None:
    if end < start:
        raise DomainError("'to' must be on or after 'from'", code="INVALID_DATES")
    if (end - start).days > limit:
        raise DomainError(f"Range is limited to {limit} days", code="RANGE_TOO_LONG")


def _all_pages[T](fetch: Callable[[PageParams], tuple[list[T], int]]) -> list[T]:
    out: list[T] = []
    page = 1
    while True:
        rows, total = fetch(PageParams(page=page, page_size=100))
        out += rows
        if len(out) >= total or not rows:
            return out
        page += 1


def _visible_projects(db: Session, user: CurrentUser) -> list[Project]:
    ids = project_ids_for(db, user)
    stmt = select(Project).where(
        Project.organization_id == user.org_id, Project.archived_at.is_(None)
    )
    if ids is not None:
        stmt = stmt.where(Project.id.in_(ids))
    return list(db.scalars(stmt.order_by(Project.status, Project.code)))


def _open_violations(
    db: Session, org_id: uuid.UUID, project_ids: list[uuid.UUID], contractor_id: uuid.UUID | None
) -> dict[uuid.UUID, int]:
    stmt = (
        select(SafetyViolation.project_id, func.count())
        .where(
            SafetyViolation.organization_id == org_id,
            SafetyViolation.project_id.in_(project_ids),
            SafetyViolation.status.in_(OPEN),
        )
        .group_by(SafetyViolation.project_id)
    )
    if contractor_id is not None:
        stmt = stmt.where(SafetyViolation.contractor_id == contractor_id)
    return {pid: n for pid, n in db.execute(stmt).all()}


def _violations_by_type(
    db: Session,
    org_id: uuid.UUID,
    project_ids: list[uuid.UUID],
    since: datetime,
    contractor_id: uuid.UUID | None,
) -> list[CountRow]:
    stmt = select(SafetyViolation.violation_types).where(
        SafetyViolation.organization_id == org_id,
        SafetyViolation.project_id.in_(project_ids),
        SafetyViolation.detected_at >= since,
        SafetyViolation.status != ViolationStatus.DISMISSED.value,
    )
    if contractor_id is not None:
        stmt = stmt.where(SafetyViolation.contractor_id == contractor_id)
    c: Counter[str] = Counter()
    for types in db.scalars(stmt):
        c.update(types)
    return [CountRow(key=k, label=VIOLATION_LABEL.get(k, k), count=n) for k, n in c.most_common()]


def _money(v: Decimal) -> str:
    return f"Rs {int(v):,}"


# ---- dashboard -------------------------------------------------------------------------------
def dashboard(db: Session, user: CurrentUser) -> Dashboard:
    today = org_today(db, user.org_id)
    crew = _crew(user)
    projects = _visible_projects(db, user)
    pids = [p.id for p in projects]
    live = [p for p in projects if p.status in _LIVE]
    assigned = calc.assigned_on(db, user.org_id, pids, today, crew)
    present_rows = db.execute(
        calc._worker_filter(
            select(AttendanceRecord.project_id, func.count()).where(
                AttendanceRecord.organization_id == user.org_id,
                AttendanceRecord.project_id.in_(pids),
                AttendanceRecord.work_date == today,
                AttendanceRecord.status.in_(["present", "half_day"]),
            ),
            crew,
        ).group_by(AttendanceRecord.project_id)
    ).all()
    present = {pid: n for pid, n in present_rows}
    open_v = _open_violations(db, user.org_id, pids, crew)

    cards: list[ProjectCard] = []
    for p in projects:
        prog = project_progress(db, user, p.id)
        stock = stock_view(db, user, p.id) if user.role != Role.CONTRACTOR else None
        cards.append(
            ProjectCard(
                id=p.id,
                code=p.code,
                name=p.name,
                status=ProjectStatus(p.status),
                progress_pct=prog.progress_pct,
                time_elapsed_pct=prog.time_elapsed_pct,
                on_track=prog.on_track,
                overdue_tasks=prog.overdue_tasks,
                assigned_today=assigned.get(p.id, 0),
                present_today=present.get(p.id, 0),
                open_violations=open_v.get(p.id, 0),
                low_stock=stock.low_stock_count if stock else 0,
                cost=calc.cost_breakdown(db, p, stock.material_cost)
                if stock and _sees_money(user)
                else None,
            )
        )

    trend = calc.day_counts(
        db, user.org_id, pids, today - timedelta(days=TREND_DAYS - 1), today, crew
    )
    since = datetime.now(UTC) - timedelta(days=SAFETY_DAYS)
    by_type = _violations_by_type(db, user.org_id, pids, since, crew) if pids else []
    alerts, _ = list_notifications(db, user, PageParams(page=1, page_size=6), unread=True)

    total_present = sum(present.values())
    total_assigned = sum(assigned.values())
    tiles: list[Tile] = []
    contracts = None
    if user.role == Role.CONTRACTOR:
        contracts = _all_pages(lambda pp: list_contracts(db, user, pp))
        balance = sum((c.balance for c in contracts if c.status != "cancelled"), Decimal(0))
        own = db.scalar(
            select(func.count()).where(
                Worker.organization_id == user.org_id,
                Worker.contractor_id == crew,
                Worker.archived_at.is_(None),
            )
        )
        tiles = [
            Tile(key="workers", label="My workers", value=str(own or 0), href="/workers"),
            Tile(
                key="present",
                label="On site today",
                value=f"{total_present} / {total_assigned}",
                tone="good" if total_assigned and total_present >= total_assigned else "default",
            ),
            Tile(
                key="balance",
                label="Contract balance due",
                value=_money(balance),
                hint=f"{len(contracts)} contract(s)",
                href="/contractors",
            ),
            Tile(
                key="violations",
                label="Open violations (my crew)",
                value=str(sum(open_v.values())),
                tone="bad" if sum(open_v.values()) else "good",
            ),
        ]
    else:
        behind = sum(1 for c in cards if c.status == ProjectStatus.ACTIVE and not c.on_track)
        tiles = [
            Tile(
                key="projects",
                label="Active projects",
                value=str(sum(1 for p in projects if p.status == ProjectStatus.ACTIVE)),
                hint=f"{behind} behind schedule" if behind else "all on track",
                tone="warn" if behind else "good",
                href="/projects",
            ),
            Tile(
                key="present",
                label="On site today",
                value=f"{total_present} / {total_assigned}",
                hint="present / assigned",
            ),
            Tile(
                key="violations",
                label="Open safety violations",
                value=str(sum(open_v.values())),
                tone="bad" if sum(open_v.values()) else "good",
            ),
        ]
        if user.role != Role.VIEWER:
            low = sum(c.low_stock for c in cards)
            tiles.append(
                Tile(
                    key="low_stock",
                    label="Low-stock items",
                    value=str(low),
                    tone="warn" if low else "good",
                    href="/materials",
                )
            )
        if _sees_money(user):
            budget = sum((p.budget for p in live), Decimal(0))
            spent = sum((c.cost.total for c in cards if c.cost and c.status in _LIVE), Decimal(0))
            tiles.append(
                Tile(
                    key="cost",
                    label="Spent (live projects)",
                    value=_money(spent),
                    hint=f"of {_money(budget)} budget" if budget else None,
                    tone="bad" if budget and spent > budget else "default",
                )
            )
    return Dashboard(
        role=user.role,
        today=today,
        tiles=tiles,
        projects=cards,
        attendance_trend=trend,
        violations_by_type=by_type,
        alerts=[NotificationOut.model_validate(a) for a in alerts],
        contracts=contracts,
    )


# ---- project overview
def _expiring(
    db: Session, user: CurrentUser, project: Project, today: date
) -> list[ExpiringPolicy]:
    window = _window(db, user.org_id)
    crew = _crew(user)
    on_site = select(WorkerAssignment.worker_id).where(
        WorkerAssignment.project_id == project.id,
        WorkerAssignment.start_date <= today,
        or_(WorkerAssignment.end_date.is_(None), WorkerAssignment.end_date >= today),
    )
    if crew is not None:
        on_site = on_site.join(Worker, Worker.id == WorkerAssignment.worker_id).where(
            Worker.contractor_id == crew
        )
    P = InsurancePolicy
    cond = [and_(P.scope == "worker", P.worker_id.in_(on_site))]
    if crew is None:
        cond.append(and_(P.scope == "project", P.project_id == project.id))
    rows = db.execute(
        select(P, Worker.full_name)
        .outerjoin(Worker, Worker.id == P.worker_id)
        .where(
            P.organization_id == user.org_id,
            P.archived_at.is_(None),
            or_(*cond),
            P.end_date >= today - timedelta(days=30),
            P.end_date <= today + timedelta(days=window),
        )
        .order_by(P.end_date)
    ).all()
    out = []
    for p, wname in rows:
        st = status_of(p.start_date, p.end_date, today, window)
        if st not in (PolicyStatus.EXPIRING_SOON, PolicyStatus.EXPIRED):
            continue
        out.append(
            ExpiringPolicy(
                id=p.id,
                label=f"{wname} · {p.policy_number}" if wname else f"Site · {p.policy_number}",
                provider=p.provider,
                end_date=p.end_date,
                status=st,
                days_to_expiry=(p.end_date - today).days,
            )
        )
    return out


def overview(db: Session, user: CurrentUser, project_id: uuid.UUID) -> ProjectOverview:
    project = get_project(db, user, project_id)
    today = org_today(db, user.org_id)
    crew = _crew(user)
    prog = project_progress(db, user, project_id)
    tasks = [t for m in prog.milestones for t in m.tasks]
    s = summary(db, user, project_id, today - timedelta(days=SAFETY_DAYS - 1), today)
    stock = stock_view(db, user, project_id) if crew is None else None
    uninsured = (
        len(uninsured_workers(db, user, project_id))
        if user.role in (Role.ORG_ADMIN, Role.SITE_MANAGER)
        else None
    )
    start = max(project.start_date, today - timedelta(days=TREND_DAYS - 1))
    trend_start = min(start, today)
    return ProjectOverview(
        project_id=project_id,
        today=today,
        attendance_today=calc.today_attendance(db, user.org_id, project_id, today, crew),
        progress=OverviewProgress(
            progress_pct=prog.progress_pct,
            time_elapsed_pct=prog.time_elapsed_pct,
            on_track=prog.on_track,
            overdue_tasks=prog.overdue_tasks,
            tasks=len(tasks),
            tasks_done=sum(1 for t in tasks if t.status == TaskStatus.DONE),
        ),
        safety=OverviewSafety(
            open_violations=s.open_violations,
            violations_30d=s.violations,
            open_incidents=s.open_incidents,
            days_since_last_injury=s.days_since_last_injury,
            compliance_pct_30d=s.compliance_pct,
        ),
        low_stock=[
            LowStockItem(
                material_id=r.material_id,
                name=r.name,
                unit=r.unit,
                balance=r.balance,
                reorder_level=r.reorder_level,
            )
            for r in (stock.rows if stock else [])
            if r.low_stock
        ],
        expiring_insurance=_expiring(db, user, project, today)
        if user.role != Role.VIEWER
        else None,
        uninsured_workers=uninsured,
        cost=calc.cost_breakdown(db, project, stock.material_cost)
        if stock and _sees_money(user)
        else None,
        attendance_trend=calc.day_counts(db, user.org_id, [project_id], trend_start, today, crew),
        progress_trend=calc.progress_series(
            db, project, calc.sample_days(project.start_date, min(today, project.expected_end_date))
        )
        if today >= project.start_date
        else [],
    )


# ---- R1 attendance
def attendance_report(
    db: Session,
    user: CurrentUser,
    project_id: uuid.UUID,
    start: date,
    end: date,
    contractor_id: uuid.UUID | None = None,
) -> AttendanceReport:
    project = get_project(db, user, project_id)
    _range(start, end, MAX_ATTENDANCE_DAYS)
    crew = _crew(user) or contractor_id
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    idx = {d: i for i, d in enumerate(days)}
    stmt = (
        select(AttendanceRecord, Worker)
        .join(Worker, Worker.id == AttendanceRecord.worker_id)
        .where(
            AttendanceRecord.organization_id == user.org_id,
            AttendanceRecord.project_id == project_id,
            AttendanceRecord.work_date.between(start, end),
        )
        .order_by(Worker.full_name, AttendanceRecord.work_date)
    )
    if crew is not None:
        stmt = stmt.where(Worker.contractor_id == crew)
    names = {
        c.id: c.company_name or c.name
        for c in db.scalars(select(Contractor).where(Contractor.organization_id == user.org_id))
    }
    rows: dict[uuid.UUID, AttendanceWorkerRow] = {}
    daily = {d: DayCounts(day=d) for d in days}
    for rec, w in db.execute(stmt).all():
        row = rows.get(w.id)
        if row is None:
            row = rows[w.id] = AttendanceWorkerRow(
                worker_id=w.id,
                full_name=w.full_name,
                trade=w.trade,
                employer=names.get(w.contractor_id, "—") if w.contractor_id else "Direct",
                days=[None] * len(days),
                present=0,
                half_day=0,
                absent=0,
                leave=0,
                overtime_hours=Decimal(0),
                man_days=Decimal(0),
            )
        row.days[idx[rec.work_date]] = CODE.get(rec.status)
        setattr(row, rec.status, getattr(row, rec.status) + 1)
        row.overtime_hours += rec.overtime_hours
        setattr(daily[rec.work_date], rec.status, getattr(daily[rec.work_date], rec.status) + 1)
    for row in rows.values():
        row.man_days = Decimal(row.present) + Decimal(row.half_day) / 2
    all_rows = list(rows.values())
    return AttendanceReport(
        project_id=project.id,
        project_code=project.code,
        project_name=project.name,
        start=start,
        end=end,
        days=days,
        rows=None if user.role == Role.VIEWER else all_rows,
        daily=list(daily.values()),
        present=sum(r.present for r in all_rows),
        half_day=sum(r.half_day for r in all_rows),
        absent=sum(r.absent for r in all_rows),
        leave=sum(r.leave for r in all_rows),
        overtime_hours=sum((r.overtime_hours for r in all_rows), Decimal(0)),
        man_days=sum((r.man_days for r in all_rows), Decimal(0)),
    )


# ---- R4 contractor ledger
def ledger_report(
    db: Session,
    user: CurrentUser,
    contractor_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
) -> LedgerReport:
    contracts = _all_pages(
        lambda pp: list_contracts(db, user, pp, project_id=project_id, contractor_id=contractor_id)
    )
    out = [
        LedgerContract(
            contract=c,
            payments=[
                LedgerPayment(
                    id=p.id,
                    paid_on=p.paid_on,
                    amount=p.amount,
                    method=p.method,
                    reference=p.reference,
                    note=p.note,
                )
                for p in sorted(list_payments(db, user, c.id), key=lambda p: p.paid_on)
            ],
        )
        for c in contracts
    ]
    live = [c for c in contracts if c.status != "cancelled"]
    return LedgerReport(
        contracts=out,
        agreed=sum((c.agreed_amount for c in live), Decimal(0)),
        paid=sum((c.paid_amount for c in contracts), Decimal(0)),
        balance=sum((c.balance for c in live), Decimal(0)),
    )


# ---- R5 materials
def materials_report(
    db: Session, user: CurrentUser, project_id: uuid.UUID, start: date, end: date
) -> MaterialsReport:
    project = get_project(db, user, project_id)
    _range(start, end)
    view = stock_view(db, user, project_id)
    moves: dict[uuid.UUID, PeriodMovement] = {}
    for mid, typ, qty, signed, cost in db.execute(
        select(
            MaterialTransaction.material_id,
            MaterialTransaction.type,
            func.sum(MaterialTransaction.quantity),
            func.sum(MaterialTransaction.signed_quantity),
            func.coalesce(func.sum(MaterialTransaction.total_cost), 0),
        )
        .where(
            MaterialTransaction.project_id == project_id,
            MaterialTransaction.txn_date.between(start, end),
        )
        .group_by(MaterialTransaction.material_id, MaterialTransaction.type)
    ).all():
        m = moves.setdefault(mid, PeriodMovement())
        if typ == MaterialTxnType.ADJUSTED:
            m.adjusted += signed
        else:
            setattr(m, typ, getattr(m, typ) + qty)
        if typ in (MaterialTxnType.RECEIVED, MaterialTxnType.TRANSFER_IN):
            m.received_cost += Decimal(cost or 0)
    rows = [
        MaterialsReportRow(**r.model_dump(), period=moves.get(r.material_id, PeriodMovement()))
        for r in view.rows
    ]
    return MaterialsReport(
        project_id=project.id,
        project_code=project.code,
        project_name=project.name,
        start=start,
        end=end,
        budget=view.budget,
        material_cost=view.material_cost,
        cost_pct_of_budget=view.cost_pct_of_budget,
        low_stock_count=view.low_stock_count,
        period_received_cost=sum((r.period.received_cost for r in rows), Decimal(0)),
        rows=rows,
    )


# ---- R6 progress
def progress_report(
    db: Session, user: CurrentUser, project_id: uuid.UUID, start: date, end: date
) -> ProgressReport:
    project = get_project(db, user, project_id)
    _range(start, end)
    today = org_today(db, user.org_id)
    prog = project_progress(db, user, project_id)
    ups = db.execute(
        select(ProgressUpdate, Task.name, Milestone.name, User.full_name)
        .join(Task, Task.id == ProgressUpdate.task_id)
        .join(Milestone, Milestone.id == Task.milestone_id)
        .outerjoin(User, User.id == ProgressUpdate.created_by)
        .where(
            ProgressUpdate.project_id == project_id,
            ProgressUpdate.effective_date.between(start, end),
        )
        .order_by(ProgressUpdate.effective_date, ProgressUpdate.created_at)
    ).all()
    lo, hi = max(start, project.start_date), min(end, today)
    reports = {
        r.report_date: r
        for r in db.scalars(
            select(DailyReport).where(
                DailyReport.project_id == project_id, DailyReport.report_date.between(start, end)
            )
        )
    }
    worked = set(
        db.scalars(
            select(AttendanceRecord.work_date)
            .where(
                AttendanceRecord.project_id == project_id,
                AttendanceRecord.work_date.between(lo, hi),
                AttendanceRecord.status.in_(["present", "half_day"]),
            )
            .distinct()
        )
    )
    submitted = {d for d, r in reports.items() if r.status == "submitted"}
    issues = Counter(
        db.scalars(
            select(DprIssue.category).where(
                DprIssue.daily_report_id.in_([r.id for r in reports.values()])
            )
        )
    )
    return ProgressReport(
        project_id=project.id,
        project_code=project.code,
        project_name=project.name,
        start=start,
        end=end,
        progress_pct=prog.progress_pct,
        time_elapsed_pct=prog.time_elapsed_pct,
        on_track=prog.on_track,
        overdue_tasks=prog.overdue_tasks,
        milestones=prog.milestones,
        updates=[
            ProgressReportUpdate(
                task_name=tname,
                milestone_name=mname,
                previous_pct=u.previous_pct,
                new_pct=u.new_pct,
                effective_date=u.effective_date,
                note=u.note,
                is_late=u.is_late,
                by=uname,
            )
            for u, tname, mname, uname in ups
        ],
        series=calc.progress_series(db, project, calc.sample_days(lo, hi)) if hi >= lo else [],
        dprs_submitted=len(submitted),
        dprs_missing=sorted(worked - submitted),
        issues_by_category=[
            CountRow(key=k, label=ISSUE_LABELS.get(k, k), count=n) for k, n in issues.most_common()
        ],
    )


# ---- R7 safety
def safety_report(
    db: Session, storage: Storage, user: CurrentUser, project_id: uuid.UUID, start: date, end: date
) -> SafetyReport:
    project = get_project(db, user, project_id)
    _range(start, end)
    return SafetyReport(
        project_id=project.id,
        project_code=project.code,
        project_name=project.name,
        summary=summary(db, user, project_id, start, end),
        violations=list_violations(db, storage, user, project_id, start=start, end=end, limit=1000),
    )


# ---- R8 insurance
def insurance_report(
    db: Session,
    user: CurrentUser,
    project_id: uuid.UUID | None = None,
    status: PolicyStatus | None = None,
) -> InsuranceReport:
    if user.role not in (Role.ORG_ADMIN, Role.SITE_MANAGER):
        raise Forbidden("Only admins and site managers can see the insurance report")
    if project_id:
        get_project(db, user, project_id)
    today = org_today(db, user.org_id)
    policies = _all_pages(
        lambda pp: list_policies(db, user, pp, project_id=project_id, status=status)
    )
    if project_id:  # also the worker policies of people on this project
        on_site = set(
            db.scalars(
                select(WorkerAssignment.worker_id).where(
                    WorkerAssignment.project_id == project_id,
                    WorkerAssignment.start_date <= today,
                    or_(WorkerAssignment.end_date.is_(None), WorkerAssignment.end_date >= today),
                )
            )
        )
        if on_site:
            extra = _all_pages(lambda pp: list_policies(db, user, pp, status=status))
            seen = {p.id for p in policies}
            policies += [p for p in extra if p.worker_id in on_site and p.id not in seen]
    by = Counter(p.status for p in policies)
    labels = {
        "active": "Active",
        "expiring_soon": "Expiring soon",
        "expired": "Expired",
        "upcoming": "Upcoming",
    }
    projects = (
        [get_project(db, user, project_id)]
        if project_id
        else [p for p in _visible_projects(db, user) if p.status in _LIVE]
    )
    return InsuranceReport(
        today=today,
        policies=sorted(policies, key=lambda p: p.end_date),
        by_status=[
            CountRow(key=k, label=labels[k], count=by.get(PolicyStatus(k), 0)) for k in labels
        ],
        uninsured=[
            UninsuredRow(
                project_id=p.id,
                project_code=p.code,
                project_name=p.name,
                workers=len(uninsured_workers(db, user, p.id)),
            )
            for p in projects
        ],
    )


# ---- R9 project summary
def project_summary(db: Session, user: CurrentUser, project_id: uuid.UUID) -> ProjectSummary:
    if user.role not in (Role.ORG_ADMIN, Role.SITE_MANAGER):
        raise Forbidden("Only admins and site managers can see the project summary")
    project = get_project(db, user, project_id)
    ov = overview(db, user, project_id)
    today = ov.today
    start = max(project.start_date, today - timedelta(days=29))
    days = calc.day_counts(db, user.org_id, [project_id], start, today) if today >= start else []
    tot = DayCounts(day=start)
    for d in days:
        tot.present += d.present
        tot.half_day += d.half_day
        tot.absent += d.absent
        tot.leave += d.leave
    prog = project_progress(db, user, project_id)
    return ProjectSummary(
        project_id=project.id,
        code=project.code,
        name=project.name,
        client_name=project.client_name,
        address=project.address,
        status=ProjectStatus(project.status),
        start_date=project.start_date,
        expected_end_date=project.expected_end_date,
        generated_at=datetime.now(UTC),
        overview=ov,
        milestones=prog.milestones,
        attendance_30d=tot,
        man_days_30d=Decimal(tot.present) + Decimal(tot.half_day) / 2,
        safety=summary(db, user, project_id, start, today),
        stock=stock_view(db, user, project_id).rows,
        contracts=_all_pages(lambda pp: list_contracts(db, user, pp, project_id=project_id)),
    )
