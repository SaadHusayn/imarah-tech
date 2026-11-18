"""Safety: PPE violations (manual now, CV later — one table), incidents, summary (SAF-01…05).

Contractors see violations/incidents involving their own crew; viewers read everything on
their projects; admins and member site managers manage.
"""

import uuid
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import UploadFile
from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.orm import Session

from app.common.audit import record_audit
from app.common.enums import FileKind, IncidentStatus, Role, ViolationStatus
from app.core.errors import Conflict, DomainError, Forbidden, NotFound
from app.core.storage import Storage
from app.modules.attendance.models import AttendanceRecord
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contractor
from app.modules.files.models import StoredFile
from app.modules.files.service import save_upload
from app.modules.notifications.service import notify_violation
from app.modules.orgs.service import get_org, org_today
from app.modules.projects.access import get_project
from app.modules.safety.models import IncidentPhoto, IncidentWorker, SafetyIncident, SafetyViolation
from app.modules.safety.schemas import (
    ComplianceDay,
    CountRow,
    IncidentCreate,
    IncidentOut,
    IncidentUpdate,
    IncidentWorkerIn,
    IncidentWorkerOut,
    SafetySummary,
    ViolationCreate,
    ViolationOut,
    ViolationUpdate,
)
from app.modules.workforce.models import Worker

_V_NEXT = {
    "open": {"acknowledged", "resolved", "dismissed"},
    "acknowledged": {"resolved", "dismissed"},
    "resolved": set(),
    "dismissed": set(),
}
_I_NEXT = {"open": {"investigating", "closed"}, "investigating": {"closed"}, "closed": set()}
TYPE_LABEL = {
    "no_helmet": "No helmet",
    "no_vest": "No vest",
    "no_boots": "No boots",
    "no_gloves": "No gloves",
    "no_mask": "No mask",
    "no_harness": "No harness",
}


def _manager(user: CurrentUser) -> bool:
    return user.role in (Role.ORG_ADMIN, Role.SITE_MANAGER)


def _require_manager(user: CurrentUser) -> None:
    if not _manager(user):
        raise Forbidden("Only admins and site managers manage safety records")


def _worker_in_org(db: Session, user: CurrentUser, worker_id: uuid.UUID) -> Worker:
    w = db.scalar(
        select(Worker).where(Worker.id == worker_id, Worker.organization_id == user.org_id)
    )
    if w is None:
        raise DomainError("Worker not found", code="WORKER_NOT_FOUND")
    return w


# ---- violations ---------------------------------------------------------------------
def _violation_out(
    db: Session, storage: Storage, user: CurrentUser, v: SafetyViolation
) -> ViolationOut:
    worker = db.get(Worker, v.worker_id) if v.worker_id else None
    contractor = db.get(Contractor, v.contractor_id) if v.contractor_id else None
    thumb = None
    if v.snapshot_file_id:
        f = db.get(StoredFile, v.snapshot_file_id)
        if f:
            thumb = storage.presigned_get_url(f.thumbnail_key or f.storage_key)
    return ViolationOut(
        id=v.id,
        project_id=v.project_id,
        worker_id=v.worker_id,
        worker_name=worker.full_name if worker else None,
        contractor_id=v.contractor_id,
        contractor_name=(contractor.company_name or contractor.name) if contractor else None,
        violation_types=v.violation_types,
        detected_at=v.detected_at,
        source=v.source,
        id_confidence=v.id_confidence,
        camera_id=v.camera_id,
        snapshot_file_id=v.snapshot_file_id,
        snapshot_thumb_url=thumb,
        status=v.status,
        reviewed_at=v.reviewed_at,
        resolution_note=v.resolution_note,
        description=v.description,
        can_edit=_manager(user),
    )


def _scoped_violations(user: CurrentUser, project_id: uuid.UUID) -> Select[SafetyViolation]:
    stmt = select(SafetyViolation).where(
        SafetyViolation.organization_id == user.org_id, SafetyViolation.project_id == project_id
    )
    if user.role == Role.CONTRACTOR:
        stmt = stmt.where(SafetyViolation.contractor_id == user.contractor_id)
    return stmt


def list_violations(
    db: Session,
    storage: Storage,
    user: CurrentUser,
    project_id: uuid.UUID,
    *,
    status: ViolationStatus | None = None,
    worker_id: uuid.UUID | None = None,
    anonymous: bool | None = None,
    source: str | None = None,
    start: date | None = None,
    end: date | None = None,
    limit: int = 200,
) -> list[ViolationOut]:
    get_project(db, user, project_id)
    tz = ZoneInfo(get_org(db, user.org_id).timezone)
    stmt = _scoped_violations(user, project_id)
    if status:
        stmt = stmt.where(SafetyViolation.status == status.value)
    if worker_id:
        stmt = stmt.where(SafetyViolation.worker_id == worker_id)
    if anonymous is True:
        stmt = stmt.where(SafetyViolation.worker_id.is_(None))
    elif anonymous is False:
        stmt = stmt.where(SafetyViolation.worker_id.isnot(None))
    if source:
        stmt = stmt.where(SafetyViolation.source == source)
    if start:
        stmt = stmt.where(
            SafetyViolation.detected_at >= datetime.combine(start, datetime.min.time(), tz)
        )
    if end:
        stmt = stmt.where(
            SafetyViolation.detected_at
            < datetime.combine(end + timedelta(days=1), datetime.min.time(), tz)
        )
    rows = db.scalars(stmt.order_by(SafetyViolation.detected_at.desc()).limit(limit))
    return [_violation_out(db, storage, user, v) for v in rows]


def create_violation(
    db: Session, storage: Storage, user: CurrentUser, project_id: uuid.UUID, data: ViolationCreate
) -> ViolationOut:
    _require_manager(user)
    get_project(db, user, project_id, write=True)
    if data.detected_at > datetime.now(UTC) + timedelta(minutes=5):
        raise DomainError("Time cannot be in the future", code="FUTURE_DATE")
    contractor_id = None
    if data.worker_id:
        contractor_id = _worker_in_org(db, user, data.worker_id).contractor_id  # BR-SAF-1
    v = SafetyViolation(
        organization_id=user.org_id,
        project_id=project_id,
        worker_id=data.worker_id,
        contractor_id=contractor_id,
        violation_types=[t.value for t in data.violation_types],
        detected_at=data.detected_at,
        source="manual",
        description=(data.description or "").strip() or None,
        created_by=user.id,
    )
    db.add(v)
    db.flush()
    notify_violation(db, v)
    db.commit()
    db.refresh(v)
    return _violation_out(db, storage, user, v)


def _violation_for(db: Session, user: CurrentUser, violation_id: uuid.UUID) -> SafetyViolation:
    v = db.scalar(
        select(SafetyViolation).where(
            SafetyViolation.id == violation_id, SafetyViolation.organization_id == user.org_id
        )
    )
    if v is None or (user.role == Role.CONTRACTOR and v.contractor_id != user.contractor_id):
        raise NotFound("Violation not found")
    get_project(db, user, v.project_id)
    return v


def get_violation(
    db: Session, storage: Storage, user: CurrentUser, violation_id: uuid.UUID
) -> ViolationOut:
    return _violation_out(db, storage, user, _violation_for(db, user, violation_id))


def update_violation(
    db: Session, storage: Storage, user: CurrentUser, violation_id: uuid.UUID, data: ViolationUpdate
) -> ViolationOut:
    _require_manager(user)
    v = _violation_for(db, user, violation_id)
    get_project(db, user, v.project_id, write=True)
    fields = data.model_dump(exclude_unset=True)
    before = {"status": v.status, "worker_id": str(v.worker_id) if v.worker_id else None}
    if "worker_id" in fields:
        if v.status == ViolationStatus.DISMISSED.value:
            raise Conflict("Dismissed violations can't be tagged", code="INVALID_STATUS")
        wid = fields["worker_id"]
        v.worker_id = wid
        v.contractor_id = _worker_in_org(db, user, wid).contractor_id if wid else None
    if fields.get("status") and fields["status"] != v.status:
        new = ViolationStatus(fields["status"]).value
        if new not in _V_NEXT[v.status]:
            raise Conflict(f"Cannot move from {v.status} to {new}", code="INVALID_STATUS")
        v.status = new
        v.reviewed_by, v.reviewed_at = user.id, datetime.now(UTC)
    if "resolution_note" in fields:
        v.resolution_note = (fields["resolution_note"] or "").strip() or None
    v.updated_by = user.id
    after = {"status": v.status, "worker_id": str(v.worker_id) if v.worker_id else None}
    if before != after:
        record_audit(
            db,
            organization_id=user.org_id,
            actor_user_id=user.id,
            entity_type="safety_violation",
            entity_id=v.id,
            action="status_change" if before["status"] != after["status"] else "tag_worker",
            before=before,
            after=after,
            reason=v.resolution_note,
        )
    db.commit()
    db.refresh(v)
    return _violation_out(db, storage, user, v)


def set_violation_snapshot(
    db: Session, storage: Storage, user: CurrentUser, violation_id: uuid.UUID, upload: UploadFile
) -> ViolationOut:
    _require_manager(user)
    v = _violation_for(db, user, violation_id)
    get_project(db, user, v.project_id, write=True)
    f = save_upload(
        db,
        storage,
        organization_id=user.org_id,
        kind=FileKind.CV_SNAPSHOT,
        upload=upload,
        uploaded_by=user.id,
    )
    v.snapshot_file_id = f.id
    db.commit()
    return _violation_out(db, storage, user, v)


# ---- incidents ----------------------------------------------------------------------
def _incident_out(db: Session, user: CurrentUser, i: SafetyIncident) -> IncidentOut:
    workers = db.execute(
        select(IncidentWorker.worker_id, Worker.full_name, IncidentWorker.injury_description)
        .join(Worker, Worker.id == IncidentWorker.worker_id)
        .where(IncidentWorker.incident_id == i.id)
        .order_by(Worker.full_name)
    ).all()
    photos = list(
        db.scalars(select(IncidentPhoto.file_id).where(IncidentPhoto.incident_id == i.id))
    )
    return IncidentOut(
        id=i.id,
        project_id=i.project_id,
        type=i.type,
        severity=i.severity,
        occurred_at=i.occurred_at,
        location=i.location,
        description=i.description,
        immediate_action=i.immediate_action,
        status=i.status,
        violation_id=i.violation_id,
        workers=[
            IncidentWorkerOut(worker_id=w, full_name=n, injury_description=d) for w, n, d in workers
        ],
        photo_file_ids=photos,
        closed_at=i.closed_at,
        created_at=i.created_at,
        can_edit=_manager(user),
    )


def _set_workers(
    db: Session, user: CurrentUser, incident: SafetyIncident, workers: list[IncidentWorkerIn]
) -> None:
    db.execute(delete(IncidentWorker).where(IncidentWorker.incident_id == incident.id))
    seen: set[uuid.UUID] = set()
    for w in workers:
        if w.worker_id in seen:
            continue
        seen.add(w.worker_id)
        _worker_in_org(db, user, w.worker_id)
        db.add(
            IncidentWorker(
                organization_id=user.org_id,
                incident_id=incident.id,
                worker_id=w.worker_id,
                injury_description=(w.injury_description or "").strip() or None,
            )
        )


def _scoped_incidents(user: CurrentUser, project_id: uuid.UUID) -> Select[SafetyIncident]:
    stmt = select(SafetyIncident).where(
        SafetyIncident.organization_id == user.org_id, SafetyIncident.project_id == project_id
    )
    if user.role == Role.CONTRACTOR:
        own = (
            select(IncidentWorker.incident_id)
            .join(Worker, Worker.id == IncidentWorker.worker_id)
            .where(Worker.contractor_id == user.contractor_id)
        )
        stmt = stmt.where(SafetyIncident.id.in_(own))
    return stmt


def list_incidents(
    db: Session, user: CurrentUser, project_id: uuid.UUID, status: IncidentStatus | None = None
) -> list[IncidentOut]:
    get_project(db, user, project_id)
    stmt = _scoped_incidents(user, project_id)
    if status:
        stmt = stmt.where(SafetyIncident.status == status.value)
    return [
        _incident_out(db, user, i)
        for i in db.scalars(stmt.order_by(SafetyIncident.occurred_at.desc()))
    ]


def create_incident(
    db: Session, user: CurrentUser, project_id: uuid.UUID, data: IncidentCreate
) -> IncidentOut:
    _require_manager(user)
    get_project(db, user, project_id, write=True)
    if data.occurred_at > datetime.now(UTC) + timedelta(minutes=5):
        raise DomainError("Time cannot be in the future", code="FUTURE_DATE")
    if data.violation_id:
        v = db.get(SafetyViolation, data.violation_id)
        if v is None or v.project_id != project_id:
            raise DomainError(
                "Violation does not belong to this project", code="VIOLATION_PROJECT_MISMATCH"
            )
    i = SafetyIncident(
        organization_id=user.org_id,
        project_id=project_id,
        type=data.type.value,
        severity=data.severity.value,
        occurred_at=data.occurred_at,
        location=(data.location or "").strip() or None,
        description=data.description.strip(),
        immediate_action=(data.immediate_action or "").strip() or None,
        violation_id=data.violation_id,
        created_by=user.id,
    )
    db.add(i)
    db.flush()
    _set_workers(db, user, i, data.workers)
    db.commit()
    db.refresh(i)
    return _incident_out(db, user, i)


def _incident_for(db: Session, user: CurrentUser, incident_id: uuid.UUID) -> SafetyIncident:
    i = db.scalar(
        select(SafetyIncident).where(
            SafetyIncident.id == incident_id, SafetyIncident.organization_id == user.org_id
        )
    )
    if i is None:
        raise NotFound("Incident not found")
    if db.scalar(_scoped_incidents(user, i.project_id).where(SafetyIncident.id == i.id)) is None:
        raise NotFound("Incident not found")
    get_project(db, user, i.project_id)
    return i


def get_incident(db: Session, user: CurrentUser, incident_id: uuid.UUID) -> IncidentOut:
    return _incident_out(db, user, _incident_for(db, user, incident_id))


def update_incident(
    db: Session, user: CurrentUser, incident_id: uuid.UUID, data: IncidentUpdate
) -> IncidentOut:
    _require_manager(user)
    i = _incident_for(db, user, incident_id)
    get_project(db, user, i.project_id, write=True)
    fields = data.model_dump(exclude_unset=True)
    if i.status == IncidentStatus.CLOSED.value and set(fields) - {"status"}:
        raise Conflict("Closed incidents can't be edited", code="INCIDENT_CLOSED")
    if fields.get("status") and fields["status"] != i.status:
        new = IncidentStatus(fields["status"]).value
        if new not in _I_NEXT[i.status]:
            raise Conflict(f"Cannot move from {i.status} to {new}", code="INVALID_STATUS")
        record_audit(
            db,
            organization_id=user.org_id,
            actor_user_id=user.id,
            entity_type="safety_incident",
            entity_id=i.id,
            action="status_change",
            before={"status": i.status},
            after={"status": new},
        )
        i.status = new
        if new == IncidentStatus.CLOSED.value:
            i.closed_at, i.closed_by = datetime.now(UTC), user.id
    for k in ("severity", "location", "description", "immediate_action"):
        if k in fields and fields[k] is not None:
            setattr(
                i, k, fields[k].value if hasattr(fields[k], "value") else str(fields[k]).strip()
            )
    if data.workers is not None:
        _set_workers(db, user, i, data.workers)
    i.updated_by = user.id
    db.commit()
    db.refresh(i)
    return _incident_out(db, user, i)


def add_incident_photo(
    db: Session, storage: Storage, user: CurrentUser, incident_id: uuid.UUID, upload: UploadFile
) -> IncidentOut:
    _require_manager(user)
    i = _incident_for(db, user, incident_id)
    get_project(db, user, i.project_id, write=True)
    f = save_upload(
        db,
        storage,
        organization_id=user.org_id,
        kind=FileKind.INCIDENT_PHOTO,
        upload=upload,
        uploaded_by=user.id,
    )
    db.add(IncidentPhoto(organization_id=user.org_id, incident_id=i.id, file_id=f.id))
    db.commit()
    return _incident_out(db, user, i)


# ---- summary (SAF-05) -----------------------------------------------------------------
def _pct(num: Decimal) -> Decimal:
    return num.quantize(Decimal("0.1"), ROUND_HALF_UP)


def summary(
    db: Session, user: CurrentUser, project_id: uuid.UUID, start: date, end: date
) -> SafetySummary:
    get_project(db, user, project_id)
    if (end - start) > timedelta(days=366):
        raise DomainError("Range is limited to one year", code="RANGE_TOO_LONG")
    tz = ZoneInfo(get_org(db, user.org_id).timezone)
    lo = datetime.combine(start, datetime.min.time(), tz)
    hi = datetime.combine(end + timedelta(days=1), datetime.min.time(), tz)
    vs = list(
        db.scalars(
            _scoped_violations(user, project_id).where(
                SafetyViolation.detected_at >= lo,
                SafetyViolation.detected_at < hi,
                SafetyViolation.status != ViolationStatus.DISMISSED.value,
            )
        )
    )
    by_type: Counter[str] = Counter(t for v in vs for t in v.violation_types)
    contractor_names = dict(
        db.execute(
            select(Contractor.id, func.coalesce(Contractor.company_name, Contractor.name))
        ).all()
    )
    by_contractor: Counter[str] = Counter()
    for v in vs:
        if v.worker_id is None:
            by_contractor["anonymous"] += 1
        else:
            by_contractor[str(v.contractor_id) if v.contractor_id else "direct"] += 1
    per_worker: Counter[uuid.UUID] = Counter(v.worker_id for v in vs if v.worker_id)
    names = (
        dict(db.execute(select(Worker.id, Worker.full_name).where(Worker.id.in_(per_worker))).all())
        if per_worker
        else {}
    )

    # Daily compliance = 1 − violators / people on site (present or half day).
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
    violators: dict[date, set[Any]] = defaultdict(set)
    for v in vs:
        day = v.detected_at.astimezone(tz).date()
        violators[day].add(v.worker_id or v.id)  # each anonymous violation counts as one person
    series = []
    for day in sorted(set(heads) | set(violators)):
        h = heads.get(day, 0)
        n = len(violators.get(day, set()))
        pct = _pct(max(Decimal(0), Decimal(1) - Decimal(n) / Decimal(h)) * 100) if h else Decimal(0)
        series.append(ComplianceDay(day=day, headcount=h, violators=n, compliance_pct=pct))
    with_heads = [d for d in series if d.headcount]
    overall = (
        _pct(sum((d.compliance_pct for d in with_heads), Decimal(0)) / len(with_heads))
        if with_heads
        else None
    )

    inc_stmt = _scoped_incidents(user, project_id)
    incidents = list(
        db.scalars(
            inc_stmt.where(SafetyIncident.occurred_at >= lo, SafetyIncident.occurred_at < hi)
        )
    )
    open_incidents = (
        db.scalar(
            select(func.count()).select_from(
                inc_stmt.where(SafetyIncident.status != "closed").subquery()
            )
        )
        or 0
    )
    last_injury = db.scalar(
        select(func.max(SafetyIncident.occurred_at)).where(
            SafetyIncident.project_id == project_id, SafetyIncident.type.in_(["injury", "fatality"])
        )
    )
    today = org_today(db, user.org_id)
    open_v = (
        db.scalar(
            select(func.count()).select_from(
                _scoped_violations(user, project_id)
                .where(SafetyViolation.status.in_(["open", "acknowledged"]))
                .subquery()
            )
        )
        or 0
    )
    return SafetySummary(
        project_id=project_id,
        start=start,
        end=end,
        violations=len(vs),
        open_violations=open_v,
        anonymous_share_pct=_pct(Decimal(by_contractor["anonymous"]) / Decimal(len(vs)) * 100)
        if vs
        else None,
        by_type=[
            CountRow(key=k, label=TYPE_LABEL.get(k, k), count=c) for k, c in by_type.most_common()
        ],
        by_contractor=[
            CountRow(
                key=k,
                label="Not identified"
                if k == "anonymous"
                else "Direct hires"
                if k == "direct"
                else contractor_names.get(uuid.UUID(k), "Contractor"),
                count=c,
            )
            for k, c in by_contractor.most_common()
        ],
        repeat_offenders=[
            CountRow(key=str(w), label=names.get(w, "Worker"), count=c)
            for w, c in per_worker.most_common(5)
            if c >= 2
        ],
        open_incidents=open_incidents,
        incidents=len(incidents),
        days_since_last_injury=(today - last_injury.astimezone(tz).date()).days
        if last_injury
        else None,
        compliance_pct=overall,
        compliance_by_day=series,
    )


def worker_violations(
    db: Session, storage: Storage, user: CurrentUser, worker_id: uuid.UUID
) -> list[ViolationOut]:
    """Violations of one worker across projects the user can see."""
    from app.modules.projects.access import project_ids_for

    w = db.scalar(
        select(Worker).where(Worker.id == worker_id, Worker.organization_id == user.org_id)
    )
    if w is None or (user.role == Role.CONTRACTOR and w.contractor_id != user.contractor_id):
        raise NotFound("Worker not found")
    stmt = select(SafetyViolation).where(SafetyViolation.worker_id == worker_id)
    ids = project_ids_for(db, user)
    if ids is not None:
        stmt = stmt.where(or_(SafetyViolation.project_id.in_(ids)))
    rows = db.scalars(stmt.order_by(SafetyViolation.detected_at.desc()).limit(100))
    return [_violation_out(db, storage, user, v) for v in rows]
