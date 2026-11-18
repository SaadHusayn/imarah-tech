"""Scheduled notification scans (docs/03-architecture.md §4.7).

Every scan is idempotent through dedupe keys, so the in-process loop can run them every few
minutes and an external cron can call them again without creating duplicates.

Dedupe keys (one notification per user per key):
- ``insurance_expiring:{policy}:{end}`` / ``insurance_expired:{policy}:{end}``
- ``low_stock:{project}:{material}:{receipts}`` — a new receipt re-arms the alert
- ``overdue_task:{task}:{planned_end}`` — moving the deadline re-arms it
- ``missing_dpr:{project}:{day}``
- ``camera_offline:{device}:{last_seen}`` — once per outage
- ``new_violation:{violation}`` (sent from the safety module, not scanned)
"""

import logging
import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.enums import (
    DprStatus,
    MaterialTxnType,
    NotificationType,
    PolicyStatus,
    ProjectStatus,
    Role,
    TaskStatus,
)
from app.modules.attendance.models import AttendanceRecord
from app.modules.auth.deps import CurrentUser
from app.modules.insurance.models import InsurancePolicy
from app.modules.insurance.service import status_of
from app.modules.integrations_cv.models import CvDevice, CvDeviceProject
from app.modules.integrations_cv.service import OFFLINE_AFTER
from app.modules.materials.models import MaterialTransaction
from app.modules.materials.service import stock_view
from app.modules.notifications.schemas import ScanResult
from app.modules.notifications.service import notify, recipients
from app.modules.orgs.models import Organization
from app.modules.orgs.schemas import OrgSettings
from app.modules.progress.models import DailyReport
from app.modules.projects.models import Project, Task
from app.modules.workforce.models import Worker, WorkerAssignment

log = logging.getLogger("imarah.notifications")

LIVE_PROJECTS = (ProjectStatus.PLANNING.value, ProjectStatus.ACTIVE.value)
EXPIRED_LOOKBACK_DAYS = 30  # don't flood a new org with years-old expired policies
DPR_LOOKBACK_DAYS = 3


def system_user(org_id: uuid.UUID) -> CurrentUser:
    """Org-admin identity for jobs that reuse read services (never written to audit)."""
    return CurrentUser(
        id=uuid.UUID(int=0),
        organization_id=org_id,
        role=Role.ORG_ADMIN,
        email="system@imarah.tech",
        full_name="System",
        contractor_id=None,
        must_change_password=False,
    )


def _projects(db: Session, org_id: uuid.UUID) -> list[Project]:
    return list(
        db.scalars(
            select(Project).where(
                Project.organization_id == org_id,
                Project.archived_at.is_(None),
                Project.status.in_(LIVE_PROJECTS),
            )
        )
    )


# ---- insurance --------------------------------------------------------------------------
def scan_insurance(db: Session, org_id: uuid.UUID, today: date, window: int) -> int:
    made = 0
    policies = db.scalars(
        select(InsurancePolicy).where(
            InsurancePolicy.organization_id == org_id,
            InsurancePolicy.archived_at.is_(None),
            InsurancePolicy.end_date >= today - timedelta(days=EXPIRED_LOOKBACK_DAYS),
            InsurancePolicy.end_date <= today + timedelta(days=window),
        )
    )
    for p in policies:
        st = status_of(p.start_date, p.end_date, today, window)
        if st not in (PolicyStatus.EXPIRING_SOON, PolicyStatus.EXPIRED):
            continue
        who = f"policy {p.policy_number}"
        project_ids: set[uuid.UUID] = set()
        contractor_id = None
        link = "/insurance"
        if p.scope == "project" and p.project_id:
            project_ids = {p.project_id}
            link = f"/projects/{p.project_id}/insurance"
        elif p.worker_id:
            w = db.get(Worker, p.worker_id)
            if w:
                who = f"{w.full_name}'s {who}"
                contractor_id = w.contractor_id
                project_ids = set(
                    db.scalars(
                        select(WorkerAssignment.project_id).where(
                            WorkerAssignment.worker_id == w.id,
                            WorkerAssignment.start_date <= today,
                            (WorkerAssignment.end_date.is_(None))
                            | (WorkerAssignment.end_date >= today),
                        )
                    )
                )
        if st == PolicyStatus.EXPIRED:
            type_, title = NotificationType.INSURANCE_EXPIRED, f"Insurance expired: {who}"
            body = f"{p.provider} cover ended on {p.end_date:%d %b %Y}."
        else:
            days = (p.end_date - today).days
            when = "today" if days == 0 else f"in {days} day{'s' if days != 1 else ''}"
            type_, title = NotificationType.INSURANCE_EXPIRING, f"Insurance expiring {when}"
            body = f"{who.capitalize()} ({p.provider}) ends on {p.end_date:%d %b %Y}."
        made += notify(
            db,
            org_id,
            recipients(db, org_id, project_ids=project_ids, contractor_id=contractor_id),
            type_=type_,
            title=title,
            body=body,
            link=link,
            entity_type="insurance_policy",
            entity_id=p.id,
            dedupe_key=f"{type_.value}:{p.id}:{p.end_date}",
        )
    return made


# ---- materials ----------------------------------------------------------------------------
def scan_low_stock(db: Session, org_id: uuid.UUID) -> int:
    made = 0
    sys = system_user(org_id)
    for project in _projects(db, org_id):
        view = stock_view(db, sys, project.id)
        low = [r for r in view.rows if r.low_stock]
        if not low:
            continue
        receipts = dict(
            db.execute(
                select(MaterialTransaction.material_id, func.count())
                .where(
                    MaterialTransaction.project_id == project.id,
                    MaterialTransaction.type.in_(
                        [MaterialTxnType.RECEIVED.value, MaterialTxnType.TRANSFER_IN.value]
                    ),
                )
                .group_by(MaterialTransaction.material_id)
            ).all()
        )
        users = recipients(db, org_id, project_ids=[project.id])
        for r in low:
            made += notify(
                db,
                org_id,
                users,
                type_=NotificationType.LOW_STOCK,
                title=f"Low stock: {r.name} at {project.code}",
                body=f"{r.balance.normalize():f} {r.unit} left (reorder at "
                f"{(r.reorder_level or 0):f}).",
                link=f"/projects/{project.id}/materials",
                entity_type="material",
                entity_id=r.material_id,
                dedupe_key=(
                    f"low_stock:{project.id}:{r.material_id}:{receipts.get(r.material_id, 0)}"
                ),
            )
    return made


# ---- progress ----------------------------------------------------------------------------
def scan_overdue_tasks(db: Session, org_id: uuid.UUID, today: date) -> int:
    made = 0
    rows = db.execute(
        select(Task, Project)
        .join(Project, Project.id == Task.project_id)
        .where(
            Task.organization_id == org_id,
            Task.archived_at.is_(None),
            Task.status != TaskStatus.DONE.value,
            Task.planned_end < today,
            Project.archived_at.is_(None),
            Project.status.in_(LIVE_PROJECTS),
        )
    ).all()
    from app.modules.contractors.models import Contract

    for task, project in rows:
        contractor_id = None
        if task.contract_id:
            c = db.get(Contract, task.contract_id)
            contractor_id = c.contractor_id if c else None
        assert task.planned_end is not None
        made += notify(
            db,
            org_id,
            recipients(db, org_id, project_ids=[project.id], contractor_id=contractor_id),
            type_=NotificationType.OVERDUE_TASK,
            title=f"Task overdue: {task.name}",
            body=f"{project.code} · due {task.planned_end:%d %b %Y}, "
            f"{task.progress_pct.normalize():f}% done.",
            link=f"/projects/{project.id}/plan",
            entity_type="task",
            entity_id=task.id,
            dedupe_key=f"overdue_task:{task.id}:{task.planned_end}",
        )
    return made


def scan_missing_dpr(db: Session, org_id: uuid.UUID, today: date) -> int:
    """A day with attendance but no submitted daily report (PRG-07), looking back 3 days."""
    made = 0
    start = today - timedelta(days=DPR_LOOKBACK_DAYS)
    for project in _projects(db, org_id):
        worked = set(
            db.scalars(
                select(AttendanceRecord.work_date)
                .where(
                    AttendanceRecord.project_id == project.id,
                    AttendanceRecord.work_date >= max(start, project.start_date),
                    AttendanceRecord.work_date < today,
                    AttendanceRecord.status.in_(["present", "half_day"]),
                )
                .distinct()
            )
        )
        if not worked:
            continue
        submitted = set(
            db.scalars(
                select(DailyReport.report_date).where(
                    DailyReport.project_id == project.id,
                    DailyReport.report_date.in_(worked),
                    DailyReport.status == DprStatus.SUBMITTED.value,
                )
            )
        )
        missing = sorted(worked - submitted)
        if not missing:
            continue
        users = recipients(db, org_id, project_ids=[project.id])
        for d in missing:
            made += notify(
                db,
                org_id,
                users,
                type_=NotificationType.MISSING_DPR,
                title=f"Daily report missing: {project.code}, {d:%d %b}",
                body="Workers were on site but no daily report was submitted.",
                link=f"/projects/{project.id}/reports/{d.isoformat()}",
                entity_type="project",
                entity_id=project.id,
                dedupe_key=f"missing_dpr:{project.id}:{d}",
            )
    return made


# ---- CV
def scan_cameras(db: Session, org_id: uuid.UUID, now: datetime) -> int:
    made = 0
    devices = db.scalars(
        select(CvDevice).where(
            CvDevice.organization_id == org_id,
            CvDevice.is_active.is_(True),
            CvDevice.last_seen_at.is_not(None),
            CvDevice.last_seen_at < now - OFFLINE_AFTER,
            CvDevice.last_seen_at > now - timedelta(days=2),  # only fresh outages
        )
    )
    for d in devices:
        assert d.last_seen_at is not None
        pids = list(
            db.scalars(select(CvDeviceProject.project_id).where(CvDeviceProject.device_id == d.id))
        )
        made += notify(
            db,
            org_id,
            recipients(db, org_id, project_ids=pids),
            type_=NotificationType.CAMERA_OFFLINE,
            title=f"Attendance station offline: {d.name}",
            body="No heartbeat since "
            f"{d.last_seen_at.astimezone(UTC):%d %b %H:%M} UTC. Check the site laptop.",
            link="/settings/cv-devices",
            entity_type="cv_device",
            entity_id=d.id,
            dedupe_key=f"camera_offline:{d.id}:{d.last_seen_at.isoformat()}",
        )
    return made


# ---- runner
def run_org(db: Session, org: Organization, now: datetime | None = None) -> ScanResult:
    now = now or datetime.now(UTC)
    settings = OrgSettings.from_db(org.settings)
    today = now.astimezone(ZoneInfo(org.timezone)).date()
    res = ScanResult(
        insurance=scan_insurance(db, org.id, today, settings.insurance_expiry_days),
        low_stock=scan_low_stock(db, org.id),
        overdue_task=scan_overdue_tasks(db, org.id, today),
        missing_dpr=scan_missing_dpr(db, org.id, today),
        camera_offline=scan_cameras(db, org.id, now),
    )
    db.commit()
    return res


def run_all(db: Session, now: datetime | None = None) -> ScanResult:
    total = ScanResult()
    for org in db.scalars(select(Organization)):
        try:
            r = run_org(db, org, now)
        except Exception:
            db.rollback()
            log.exception("notification scan failed for org %s", org.id)
            continue
        for k, v in r.model_dump().items():
            setattr(total, k, getattr(total, k) + v)
    return total
