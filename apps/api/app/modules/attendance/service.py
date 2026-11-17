"""Daily attendance (ATT-01…04, ATT-08; BR-ATT-1, 2, 6, 7, 8)."""

import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.common.audit import record_audit
from app.common.enums import AttendanceSource, PayrollStatus, Role, Trade
from app.core.errors import Conflict, DomainError, Forbidden
from app.core.storage import Storage
from app.modules.attendance.models import AttendanceRecord
from app.modules.attendance.schemas import (
    RangeRecord,
    RecordIn,
    RecordOut,
    Sheet,
    SheetRow,
    SheetSummary,
)
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contractor
from app.modules.files.models import StoredFile
from app.modules.orgs.schemas import OrgSettings
from app.modules.orgs.service import get_org, org_today
from app.modules.payroll.models import PayrollLine, PayrollRun
from app.modules.projects.access import get_project
from app.modules.projects.models import Project
from app.modules.workforce.models import Worker, WorkerAssignment

MAX_RANGE_DAYS = 62
_TENTH = Decimal("0.1")
_FINAL = (PayrollStatus.FINALIZED.value, PayrollStatus.PAID.value)


def _assigned_on(project_id: uuid.UUID, day: date) -> Any:
    return and_(
        WorkerAssignment.project_id == project_id,
        WorkerAssignment.start_date <= day,
        or_(WorkerAssignment.end_date.is_(None), WorkerAssignment.end_date >= day),
    )


def locked_workers(
    db: Session, project_id: uuid.UUID, day: date, worker_ids: set[uuid.UUID]
) -> set[uuid.UUID]:
    """Workers whose pay for ``day`` on this project is in a finalized/paid run (BR-ATT-7)."""
    if not worker_ids:
        return set()
    rows = db.scalars(
        select(PayrollLine.worker_id)
        .join(PayrollRun, PayrollRun.id == PayrollLine.run_id)
        .where(
            PayrollLine.project_id == project_id,
            PayrollLine.worker_id.in_(worker_ids),
            PayrollLine.period.contains(day),
            PayrollRun.status.in_(_FINAL),
        )
    )
    return set(rows)


def _local(dt: datetime | None, tz: ZoneInfo) -> str | None:
    return dt.astimezone(tz).strftime("%H:%M") if dt else None


def _to_ts(day: date, hhmm: str | None, tz: ZoneInfo) -> datetime | None:
    if not hhmm:
        return None
    h, m = (int(x) for x in hhmm.split(":"))
    return datetime.combine(day, time(h, m), tzinfo=tz)


def _record_out(r: AttendanceRecord, tz: ZoneInfo) -> RecordOut:
    return RecordOut(
        status=r.status,
        check_in=_local(r.check_in, tz),
        check_out=_local(r.check_out, tz),
        overtime_hours=r.overtime_hours,
        source=r.source,
        cv_confidence=r.cv_confidence,
        flags=list(r.flags or []),
        notes=r.notes,
    )


def _can_write(user: CurrentUser) -> bool:
    # Attendance is marked by a neutral party only: org admin / site manager (D-013).
    return user.role in (Role.ORG_ADMIN, Role.SITE_MANAGER)


# ---- sheet ------------------------------------------------------------------------
def get_sheet(
    db: Session,
    storage: Storage,
    user: CurrentUser,
    project_id: uuid.UUID,
    day: date,
    *,
    contractor_id: uuid.UUID | None = None,
) -> Sheet:
    get_project(db, user, project_id)
    org = get_org(db, user.org_id)
    tz = ZoneInfo(org.timezone)
    settings = OrgSettings.from_db(org.settings)
    today = org_today(db, user.org_id)

    stmt = (
        select(Worker, Contractor.name, StoredFile.thumbnail_key)
        .join(WorkerAssignment, WorkerAssignment.worker_id == Worker.id)
        .outerjoin(Contractor, Contractor.id == Worker.contractor_id)
        .outerjoin(StoredFile, StoredFile.id == Worker.photo_file_id)
        .where(Worker.organization_id == user.org_id, _assigned_on(project_id, day))
        .order_by(Contractor.name.nulls_first(), Worker.full_name)
    )
    if user.role == Role.CONTRACTOR:
        stmt = stmt.where(Worker.contractor_id == user.contractor_id)
    if contractor_id is not None:
        stmt = stmt.where(Worker.contractor_id == contractor_id)
    workers = db.execute(stmt).all()
    ids = {w.id for w, _, _ in workers}

    records = {
        r.worker_id: r
        for r in db.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.project_id == project_id,
                AttendanceRecord.work_date == day,
                AttendanceRecord.worker_id.in_(ids),
            )
        )
    }
    locked = locked_workers(db, project_id, day, ids)

    rows: list[SheetRow] = []
    counts = {"present": 0, "half_day": 0, "absent": 0, "leave": 0}
    ot = Decimal("0")
    for w, contractor_name, thumb_key in workers:
        rec = records.get(w.id)
        if rec:
            counts[rec.status] += 1
            ot += rec.overtime_hours
        rows.append(
            SheetRow(
                worker_id=w.id,
                full_name=w.full_name,
                trade=Trade(w.trade),
                contractor_id=w.contractor_id,
                contractor_name=contractor_name,
                photo_thumb_url=storage.presigned_get_url(thumb_key) if thumb_key else None,
                record=_record_out(rec, tz) if rec else None,
                locked=w.id in locked,
            )
        )
    summary = SheetSummary(
        assigned=len(rows),
        unmarked=len(rows) - len(records),
        overtime_hours=ot,
        **counts,
    )
    if user.role == Role.VIEWER:
        rows = []  # viewers see headcount only (permission matrix: "R (summary)")
    return Sheet(
        project_id=project_id,
        date=day,
        editable=_can_write(user) and day <= today,
        is_future=day > today,
        default_check_in=settings.shift_start.strftime("%H:%M"),
        default_check_out=settings.shift_end.strftime("%H:%M"),
        rows=rows,
        summary=summary,
    )


def save_sheet(
    db: Session,
    storage: Storage,
    user: CurrentUser,
    project_id: uuid.UUID,
    day: date,
    records: list[RecordIn],
) -> Sheet:
    """Bulk upsert one day in a single transaction (ATT-01)."""
    if not _can_write(user):
        raise Forbidden("Only the site manager or admin can mark attendance")
    project: Project = get_project(db, user, project_id, write=True)
    today = org_today(db, user.org_id)
    if day > today:
        raise DomainError("Attendance cannot be marked for a future date", code="FUTURE_DATE")
    if day < project.start_date:
        raise DomainError("Date is before the project start", code="BEFORE_PROJECT_START")

    ids = {r.worker_id for r in records}
    assigned = set(
        db.scalars(
            select(WorkerAssignment.worker_id).where(
                WorkerAssignment.organization_id == user.org_id,
                WorkerAssignment.worker_id.in_(ids),
                _assigned_on(project_id, day),
            )
        )
    )
    missing = ids - assigned
    if missing:
        raise DomainError(
            "Some workers are not assigned to this project on this date",
            code="NOT_ASSIGNED_ON_DATE",
            details={"worker_ids": sorted(str(i) for i in missing)},
        )
    locked = locked_workers(db, project_id, day, ids)
    if locked:
        raise Conflict(
            "Payroll for this day is finalized; attendance is locked",
            code="ATTENDANCE_LOCKED",
            details={"worker_ids": sorted(str(i) for i in locked)},
        )

    tz = ZoneInfo(get_org(db, user.org_id).timezone)
    existing = {
        r.worker_id: r
        for r in db.scalars(
            select(AttendanceRecord)
            .where(
                AttendanceRecord.project_id == project_id,
                AttendanceRecord.work_date == day,
                AttendanceRecord.worker_id.in_(ids),
            )
            .with_for_update()
        )
    }
    for r in records:
        values = {
            "status": r.status.value,
            "check_in": _to_ts(day, r.check_in, tz),
            "check_out": _to_ts(day, r.check_out, tz),
            "overtime_hours": r.overtime_hours,
            "notes": r.notes,
        }
        rec = existing.get(r.worker_id)
        if rec is None:
            db.add(
                AttendanceRecord(
                    organization_id=user.org_id,
                    project_id=project_id,
                    worker_id=r.worker_id,
                    work_date=day,
                    source=AttendanceSource.MANUAL.value,
                    created_by=user.id,
                    **values,
                )
            )
            continue
        before = {
            "status": rec.status,
            "check_in": _local(rec.check_in, tz),
            "check_out": _local(rec.check_out, tz),
            "overtime_hours": str(rec.overtime_hours.quantize(_TENTH)),
            "source": rec.source,
        }
        after = {
            "status": r.status.value,
            "check_in": r.check_in,
            "check_out": r.check_out,
            "overtime_hours": str(r.overtime_hours.quantize(_TENTH)),
            "source": AttendanceSource.MANUAL.value,
        }
        # Unchanged rows are skipped, so saving the day keeps untouched CV records as CV.
        if {**before, "source": None} == {**after, "source": None} and rec.notes == r.notes:
            continue
        for k, v in values.items():
            setattr(rec, k, v)
        overridden = rec.source == AttendanceSource.CV.value
        rec.source = AttendanceSource.MANUAL.value
        rec.flags = []
        rec.updated_by = user.id
        record_audit(
            db,
            organization_id=user.org_id,
            actor_user_id=user.id,
            entity_type="attendance_record",
            entity_id=rec.id,
            action="override" if overridden else "update",
            before=before,
            after=after,
        )
    db.commit()
    return get_sheet(db, storage, user, project_id, day)


# ---- range (history / reports) ------------------------------------------------------
def list_range(
    db: Session,
    user: CurrentUser,
    project_id: uuid.UUID,
    start: date,
    end: date,
    worker_id: uuid.UUID | None = None,
) -> list[RangeRecord]:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers can see attendance totals only")
    get_project(db, user, project_id)
    if end < start:
        raise DomainError("'to' must be on or after 'from'", code="INVALID_DATES")
    if (end - start) > timedelta(days=MAX_RANGE_DAYS):
        raise DomainError(f"Range is limited to {MAX_RANGE_DAYS} days", code="RANGE_TOO_LONG")
    tz = ZoneInfo(get_org(db, user.org_id).timezone)
    stmt = (
        select(AttendanceRecord, Worker.full_name)
        .join(Worker, Worker.id == AttendanceRecord.worker_id)
        .where(
            AttendanceRecord.organization_id == user.org_id,
            AttendanceRecord.project_id == project_id,
            AttendanceRecord.work_date.between(start, end),
        )
        .order_by(AttendanceRecord.work_date, Worker.full_name)
    )
    if worker_id:
        stmt = stmt.where(AttendanceRecord.worker_id == worker_id)
    if user.role == Role.CONTRACTOR:
        stmt = stmt.where(Worker.contractor_id == user.contractor_id)
    rows = db.execute(stmt).all()
    final_lines = db.execute(
        select(PayrollLine.worker_id, PayrollLine.period)
        .join(PayrollRun, PayrollRun.id == PayrollLine.run_id)
        .where(PayrollLine.project_id == project_id, PayrollRun.status.in_(_FINAL))
    ).all()

    def is_locked(wid: uuid.UUID, d: date) -> bool:
        return any(w == wid and d in p for w, p in final_lines)

    return [
        RangeRecord(
            worker_id=r.worker_id,
            full_name=name,
            work_date=r.work_date,
            record=_record_out(r, tz),
            locked=is_locked(r.worker_id, r.work_date),
        )
        for r, name in rows
    ]
