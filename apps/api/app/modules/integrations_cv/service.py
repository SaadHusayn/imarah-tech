"""CV integration: devices + API keys, contract endpoints (cv-spec §6), live attendance from
sightings (BR-ATT-3) and the end-of-day close (BR-ATT-5)."""

import hashlib
import hmac
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_DOWN, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import UploadFile
from pydantic import ValidationError
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.common.audit import record_audit
from app.common.enums import (
    AttendanceFlag,
    AttendanceSource,
    AttendanceStatus,
    FileKind,
    Role,
    WorkerStatus,
)
from app.core.config import get_settings
from app.core.errors import AppError, DomainError, Forbidden, NotFound, Unauthorized
from app.core.storage import Storage
from app.modules.attendance.models import AttendanceRecord
from app.modules.attendance.service import locked_workers
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contractor
from app.modules.files.models import StoredFile
from app.modules.files.service import save_upload
from app.modules.integrations_cv.models import (
    CvCamera,
    CvClosedDay,
    CvDevice,
    CvDeviceProject,
    CvEnrollmentFailure,
    CvSighting,
)
from app.modules.integrations_cv.schemas import (
    MAX_SNAPSHOT_BYTES,
    AttendanceEvent,
    AttendanceEventsIn,
    AttendanceEventsOut,
    CameraOut,
    CvConfigOut,
    CvMaterialRef,
    CvProjectConfig,
    CvProjectSettings,
    CvStatusOut,
    CvWorker,
    CvWorkersOut,
    DeviceCreate,
    DeviceCreated,
    DeviceOut,
    DeviceUpdate,
    EnrollmentFailureOut,
    EventResult,
    HeartbeatIn,
    SafetyEvent,
    SafetyEventOut,
    SightingOut,
)
from app.modules.materials.models import Material
from app.modules.notifications.service import notify_violation
from app.modules.orgs.models import Organization
from app.modules.orgs.schemas import OrgSettings
from app.modules.projects.access import get_project
from app.modules.projects.models import Project, ProjectPpeRequirement
from app.modules.safety.models import SafetyViolation
from app.modules.workforce.models import Worker, WorkerAssignment

log = logging.getLogger("imarah.cv")

OFFLINE_AFTER = timedelta(minutes=3)
MAX_EVENT_AGE = timedelta(days=7)  # outbox retention, cv-spec §6.9
MAX_CLOCK_SKEW = timedelta(minutes=5)
CATCH_UP_DAYS = 7


# ---- API keys ------------------------------------------------------------------------
def _hash(secret: str) -> str:
    pepper = get_settings().api_key_pepper.encode()
    return hmac.new(pepper, secret.encode(), hashlib.sha256).hexdigest()


def _new_key() -> tuple[str, str, str]:
    prefix = secrets.token_hex(4)
    secret = secrets.token_urlsafe(32)
    return f"cvk_{prefix}_{secret}", prefix, _hash(secret)


def authenticate(db: Session, api_key: str | None) -> CvDevice:
    if not api_key or not api_key.startswith("cvk_") or api_key.count("_") < 2:
        raise Unauthorized("Missing or invalid API key", code="INVALID_API_KEY")
    _, prefix, secret = api_key.split("_", 2)
    device = db.scalar(select(CvDevice).where(CvDevice.key_prefix == prefix))
    if device is None or not hmac.compare_digest(device.key_hash, _hash(secret)):
        raise Unauthorized("Missing or invalid API key", code="INVALID_API_KEY")
    if not device.is_active:
        raise Unauthorized("This device has been revoked", code="DEVICE_REVOKED")
    return device


def _device_projects(db: Session, device: CvDevice) -> set[uuid.UUID]:
    rows = db.scalars(
        select(CvDeviceProject.project_id)
        .join(Project, Project.id == CvDeviceProject.project_id)
        .where(CvDeviceProject.device_id == device.id, Project.archived_at.is_(None))
    )
    return set(rows)


def _require_project(db: Session, device: CvDevice, project_id: uuid.UUID) -> Project:
    if project_id not in _device_projects(db, device):
        raise Forbidden("This key is not allowed for that project", code="PROJECT_NOT_ALLOWED")
    project = db.get(Project, project_id)
    assert project is not None
    return project


def _org(db: Session, org_id: uuid.UUID) -> tuple[Organization, OrgSettings, ZoneInfo]:
    org = db.get(Organization, org_id)
    assert org is not None
    return org, OrgSettings.from_db(org.settings), ZoneInfo(org.timezone)


# ---- device management (org admin) ------------------------------------------------------
def _require_admin(user: CurrentUser) -> None:
    if user.role != Role.ORG_ADMIN:
        raise Forbidden("Only organization admins manage CV devices")


def _camera_out(c: CvCamera, now: datetime) -> CameraOut:
    online = c.status == "online" and now - c.last_seen_at <= OFFLINE_AFTER
    return CameraOut(
        camera_id=c.camera_id,
        role=c.role,
        online=online,
        fps=c.fps,
        error=c.error,
        last_seen_at=c.last_seen_at,
    )


def _device_out(db: Session, d: CvDevice) -> DeviceOut:
    now = datetime.now(UTC)
    cams = db.scalars(
        select(CvCamera).where(CvCamera.device_id == d.id).order_by(CvCamera.camera_id)
    )
    hb = d.last_heartbeat or {}
    gallery = hb.get("gallery") or {}
    return DeviceOut(
        id=d.id,
        name=d.name,
        key_prefix=d.key_prefix,
        is_active=d.is_active,
        project_ids=sorted(_device_projects(db, d), key=str),
        last_seen_at=d.last_seen_at,
        online=bool(d.last_seen_at and now - d.last_seen_at <= OFFLINE_AFTER),
        service_version=d.service_version,
        enrolled=gallery.get("enrolled"),
        outbox_pending=hb.get("outbox_pending"),
        cameras=[_camera_out(c, now) for c in cams],
        created_at=d.created_at,
    )


def _set_projects(db: Session, user: CurrentUser, device: CvDevice, ids: list[uuid.UUID]) -> None:
    wanted = set(ids)
    found = set(
        db.scalars(
            select(Project.id).where(
                Project.organization_id == user.org_id,
                Project.id.in_(wanted),
                Project.archived_at.is_(None),
            )
        )
    )
    if found != wanted:
        raise DomainError("Unknown project", code="PROJECT_NOT_FOUND")
    db.execute(delete(CvDeviceProject).where(CvDeviceProject.device_id == device.id))
    for pid in wanted:
        db.add(CvDeviceProject(organization_id=user.org_id, device_id=device.id, project_id=pid))


def list_devices(db: Session, user: CurrentUser) -> list[DeviceOut]:
    _require_admin(user)
    rows = db.scalars(
        select(CvDevice)
        .where(CvDevice.organization_id == user.org_id)
        .order_by(CvDevice.created_at)
    )
    return [_device_out(db, d) for d in rows]


def create_device(db: Session, user: CurrentUser, data: DeviceCreate) -> DeviceCreated:
    _require_admin(user)
    key, prefix, key_hash = _new_key()
    d = CvDevice(
        organization_id=user.org_id,
        name=data.name.strip(),
        key_prefix=prefix,
        key_hash=key_hash,
        created_by=user.id,
    )
    db.add(d)
    db.flush()
    _set_projects(db, user, d, data.project_ids)
    record_audit(
        db,
        organization_id=user.org_id,
        actor_user_id=user.id,
        entity_type="cv_device",
        entity_id=d.id,
        action="create",
        after={"name": d.name, "projects": [str(p) for p in data.project_ids]},
    )
    db.commit()
    return DeviceCreated(device=_device_out(db, d), api_key=key)


def _device_for(db: Session, user: CurrentUser, device_id: uuid.UUID) -> CvDevice:
    _require_admin(user)
    d = db.scalar(
        select(CvDevice).where(CvDevice.id == device_id, CvDevice.organization_id == user.org_id)
    )
    if d is None:
        raise NotFound("Device not found")
    return d


def update_device(
    db: Session, user: CurrentUser, device_id: uuid.UUID, data: DeviceUpdate
) -> DeviceOut:
    d = _device_for(db, user, device_id)
    fields = data.model_dump(exclude_unset=True)
    if fields.get("name"):
        d.name = fields["name"].strip()
    if "project_ids" in fields and fields["project_ids"] is not None:
        _set_projects(db, user, d, fields["project_ids"])
    if (
        "is_active" in fields
        and fields["is_active"] is not None
        and fields["is_active"] != d.is_active
    ):
        d.is_active = fields["is_active"]
        d.revoked_at = None if d.is_active else datetime.now(UTC)
        record_audit(
            db,
            organization_id=user.org_id,
            actor_user_id=user.id,
            entity_type="cv_device",
            entity_id=d.id,
            action="activate" if d.is_active else "revoke",
        )
    d.updated_by = user.id
    db.commit()
    return _device_out(db, d)


def rotate_key(db: Session, user: CurrentUser, device_id: uuid.UUID) -> DeviceCreated:
    d = _device_for(db, user, device_id)
    key, prefix, key_hash = _new_key()
    d.key_prefix, d.key_hash, d.updated_by = prefix, key_hash, user.id
    record_audit(
        db,
        organization_id=user.org_id,
        actor_user_id=user.id,
        entity_type="cv_device",
        entity_id=d.id,
        action="rotate_key",
    )
    db.commit()
    return DeviceCreated(device=_device_out(db, d), api_key=key)


def project_status(db: Session, user: CurrentUser, project_id: uuid.UUID) -> CvStatusOut:
    project = get_project(db, user, project_id)
    now = datetime.now(UTC)
    device_ids = list(
        db.scalars(
            select(CvDevice.id)
            .join(CvDeviceProject, CvDeviceProject.device_id == CvDevice.id)
            .where(CvDeviceProject.project_id == project_id, CvDevice.is_active.is_(True))
        )
    )
    cams = db.scalars(
        select(CvCamera).where(CvCamera.device_id.in_(device_ids)).order_by(CvCamera.camera_id)
    )
    fails = db.execute(
        select(
            CvEnrollmentFailure.worker_id,
            Worker.full_name,
            CvEnrollmentFailure.reason,
            CvEnrollmentFailure.reported_at,
        )
        .join(Worker, Worker.id == CvEnrollmentFailure.worker_id)
        .join(WorkerAssignment, WorkerAssignment.worker_id == Worker.id)
        .where(
            CvEnrollmentFailure.device_id.in_(device_ids), WorkerAssignment.project_id == project_id
        )
        .distinct()
    ).all()
    if user.role == Role.CONTRACTOR:
        own = set(db.scalars(select(Worker.id).where(Worker.contractor_id == user.contractor_id)))
        fails = [f for f in fails if f[0] in own]
    return CvStatusOut(
        project_id=project_id,
        cv_enabled=project.cv_enabled,
        devices=len(device_ids),
        cameras=[_camera_out(c, now) for c in cams],
        enrollment_failures=[
            EnrollmentFailureOut(worker_id=w, full_name=n, reason=r, reported_at=at)
            for w, n, r, at in fails
        ],
    )


def list_sightings(
    db: Session, user: CurrentUser, project_id: uuid.UUID, day: date, worker_id: uuid.UUID | None
) -> list[SightingOut]:
    get_project(db, user, project_id)
    _, _, tz = _org(db, user.org_id)
    lo = datetime.combine(day, time.min, tz)
    stmt = (
        select(CvSighting, Worker.full_name)
        .join(Worker, Worker.id == CvSighting.worker_id)
        .where(
            CvSighting.organization_id == user.org_id,
            CvSighting.project_id == project_id,
            CvSighting.seen_at >= lo,
            CvSighting.seen_at < lo + timedelta(days=1),
        )
        .order_by(CvSighting.seen_at)
    )
    if worker_id:
        stmt = stmt.where(CvSighting.worker_id == worker_id)
    if user.role == Role.CONTRACTOR:
        stmt = stmt.where(Worker.contractor_id == user.contractor_id)
    return [
        SightingOut(
            id=s.id,
            worker_id=s.worker_id,
            full_name=name,
            camera_id=s.camera_id,
            seen_at=s.seen_at,
            direction=s.direction,
            id_confidence=s.id_confidence,
            liveness=s.liveness,
            applied=s.applied,
            note=s.note,
        )
        for s, name in db.execute(stmt).all()
    ]


# ---- contract: config / heartbeat / workers (cv-spec §6.2–6.5) --------------------------------
def config(db: Session, device: CvDevice) -> CvConfigOut:
    org, settings, tz = _org(db, device.organization_id)
    projects = db.scalars(
        select(Project).where(Project.id.in_(_device_projects(db, device))).order_by(Project.name)
    )
    cv = settings.cv
    materials = [
        CvMaterialRef(
            material_id=m.id,
            name=m.name,
            unit=m.unit,
            cv_label=m.cv_label,
            units_per_item=m.cv_units_per_item,
        )
        for m in db.scalars(
            select(Material)
            .where(
                Material.organization_id == device.organization_id, Material.archived_at.is_(None)
            )
            .order_by(Material.name)
        )
    ]
    out = []
    for p in projects:
        ppe = sorted(
            db.scalars(
                select(ProjectPpeRequirement.item).where(ProjectPpeRequirement.project_id == p.id)
            )
        )
        out.append(
            CvProjectConfig(
                project_id=p.id,
                name=p.name,
                timezone=org.timezone,
                required_ppe=ppe,
                settings=CvProjectSettings(**cv.model_dump()),
                materials=materials,
            )
        )
    return CvConfigOut(
        device_id=device.id, device_name=device.name, server_time=datetime.now(tz), projects=out
    )


def heartbeat(db: Session, device: CvDevice, data: HeartbeatIn) -> None:
    now = datetime.now(UTC)
    device.last_seen_at = now
    device.service_version = data.service_version
    device.last_heartbeat = data.model_dump(mode="json")
    for cam in data.cameras:
        db.execute(
            pg_insert(CvCamera)
            .values(
                id=uuid.uuid4(),
                organization_id=device.organization_id,
                device_id=device.id,
                camera_id=cam.camera_id,
                role=cam.role,
                status=cam.status,
                fps=cam.fps,
                error=cam.error,
                last_seen_at=now,
            )
            .on_conflict_do_update(
                constraint="uq_cv_cameras_device_camera",
                set_={
                    "role": cam.role,
                    "status": cam.status,
                    "fps": cam.fps,
                    "error": cam.error,
                    "last_seen_at": now,
                    "updated_at": now,
                },
            )
        )
    # The latest report replaces the previous failure list for this device.
    db.execute(delete(CvEnrollmentFailure).where(CvEnrollmentFailure.device_id == device.id))
    org_workers = set(
        db.scalars(
            select(Worker.id).where(
                Worker.organization_id == device.organization_id,
                Worker.id.in_({f.worker_id for f in data.enrollment_failures}),
            )
        )
    )
    for f in {f.worker_id: f for f in data.enrollment_failures}.values():
        if f.worker_id in org_workers:
            db.add(
                CvEnrollmentFailure(
                    organization_id=device.organization_id,
                    device_id=device.id,
                    worker_id=f.worker_id,
                    reason=f.reason,
                    reported_at=now,
                )
            )
    db.commit()


def _assigned_today(project_id: uuid.UUID, day: date) -> Any:
    return and_(
        WorkerAssignment.project_id == project_id,
        WorkerAssignment.start_date <= day,
        or_(WorkerAssignment.end_date.is_(None), WorkerAssignment.end_date >= day),
    )


def workers(
    db: Session, device: CvDevice, project_id: uuid.UUID, since: datetime | None
) -> CvWorkersOut:
    project = _require_project(db, device, project_id)
    _, _, tz = _org(db, device.organization_id)
    now = datetime.now(tz)
    today = now.date()
    ever = select(WorkerAssignment.worker_id).where(WorkerAssignment.project_id == project.id)
    assigned_now = set(
        db.scalars(select(WorkerAssignment.worker_id).where(_assigned_today(project.id, today)))
    )
    stmt = (
        select(Worker, func.coalesce(Contractor.company_name, Contractor.name))
        .outerjoin(Contractor, Contractor.id == Worker.contractor_id)
        .where(Worker.organization_id == device.organization_id, Worker.id.in_(ever))
        .order_by(Worker.full_name)
    )
    if since is not None:
        changed_assignments = select(WorkerAssignment.worker_id).where(
            WorkerAssignment.project_id == project.id,
            or_(
                WorkerAssignment.created_at > since,
                WorkerAssignment.updated_at > since,
                # assignments that started or ended since the last sync, by calendar
                WorkerAssignment.start_date.between(since.astimezone(tz).date(), today),
                (WorkerAssignment.end_date + 1).between(since.astimezone(tz).date(), today),
            ),
        )
        stmt = stmt.where(
            or_(
                Worker.created_at > since,
                Worker.updated_at > since,
                Worker.photo_updated_at > since,
                Worker.archived_at > since,
                Worker.id.in_(changed_assignments),
            )
        )
    out = []
    for w, contractor_name in db.execute(stmt).all():
        status = WorkerStatus.INACTIVE.value if w.archived_at else w.status
        out.append(
            CvWorker(
                worker_id=w.id,
                full_name=w.full_name,
                trade=w.trade,
                contractor_name=contractor_name,
                status=status,
                assigned_to_project=w.id in assigned_now,
                biometric_consent=w.biometric_consent,
                photo_url=f"/api/v1/integrations/cv/workers/{w.id}/photo"
                if w.photo_file_id
                else None,
                photo_updated_at=w.photo_updated_at,
            )
        )
    return CvWorkersOut(server_time=now, workers=out)


def worker_photo(
    db: Session, storage: Storage, device: CvDevice, worker_id: uuid.UUID
) -> tuple[bytes, str]:
    w = db.scalar(
        select(Worker).where(
            Worker.id == worker_id, Worker.organization_id == device.organization_id
        )
    )
    if w is None or w.photo_file_id is None or not w.biometric_consent:
        raise NotFound("Photo not found")
    allowed = _device_projects(db, device)
    on_device_project = db.scalar(
        select(func.count())
        .select_from(WorkerAssignment)
        .where(WorkerAssignment.worker_id == w.id, WorkerAssignment.project_id.in_(allowed))
    )
    if not on_device_project:
        raise NotFound("Photo not found")
    f = db.get(StoredFile, w.photo_file_id)
    if f is None:
        raise NotFound("Photo not found")
    return storage.get(f.storage_key), f.mime_type


# ---- attendance events (cv-spec §6.6, BR-ATT-3) ---------------------------------------------
@dataclass
class _Ctx:
    device: CvDevice
    settings: OrgSettings
    tz: ZoneInfo
    projects: set[uuid.UUID]
    now: datetime


def _apply(db: Session, ctx: _Ctx, ev: AttendanceEvent, sighting: CvSighting) -> None:
    """Fold one accepted sighting into the day's attendance record (live, before day end)."""
    seen = ev.seen_at.astimezone(UTC)
    day = ev.seen_at.astimezone(ctx.tz).date()
    rec = db.scalar(
        select(AttendanceRecord)
        .where(
            AttendanceRecord.worker_id == ev.worker_id,
            AttendanceRecord.project_id == ev.project_id,
            AttendanceRecord.work_date == day,
        )
        .with_for_update()
    )
    if rec is not None and rec.source == AttendanceSource.MANUAL.value:
        sighting.applied, sighting.note = False, "manual_record_exists"
        return
    if locked_workers(db, ev.project_id, day, {ev.worker_id}):
        sighting.applied, sighting.note = False, "payroll_locked"
        return
    conf = Decimal(str(round(ev.id_confidence, 3)))
    if rec is None:
        rec = AttendanceRecord(
            organization_id=ctx.device.organization_id,
            project_id=ev.project_id,
            worker_id=ev.worker_id,
            work_date=day,
            status=AttendanceStatus.PRESENT.value,
            source=AttendanceSource.CV.value,
            cv_confidence=conf,
            flags=[],
        )
        db.add(rec)
    rec.cv_confidence = max(rec.cv_confidence or conf, conf)
    if ev.direction == "entry":
        rec.check_in = min(rec.check_in, seen) if rec.check_in else seen
    elif ev.direction == "exit":
        rec.check_out = max(rec.check_out, seen) if rec.check_out else seen
    else:  # no direction: first sighting = in, last = out
        rec.check_in = min(rec.check_in, seen) if rec.check_in else seen
        if seen > rec.check_in:
            rec.check_out = max(rec.check_out, seen) if rec.check_out else seen
    if rec.check_in and rec.check_out and rec.check_out < rec.check_in:
        # exit scanned before the (later) entry scan arrived out of order — keep both, flag it
        rec.check_out = None
    rec.flags = _live_flags(rec)
    sighting.applied = True


def _live_flags(rec: AttendanceRecord) -> list[str]:
    flags = [
        f
        for f in (rec.flags or [])
        if f not in (AttendanceFlag.MISSING_EXIT, AttendanceFlag.MISSING_ENTRY)
    ]
    if rec.check_in is None:
        flags.append(AttendanceFlag.MISSING_ENTRY.value)
    elif rec.check_out is None:
        flags.append(AttendanceFlag.MISSING_EXIT.value)
    return flags


def _reject(ev: AttendanceEvent, reason: str) -> EventResult:
    return EventResult(event_id=ev.event_id, status="rejected", reason=reason)


def attendance_events(
    db: Session, device: CvDevice, data: AttendanceEventsIn
) -> AttendanceEventsOut:
    _, settings, tz = _org(db, device.organization_id)
    ctx = _Ctx(device, settings, tz, _device_projects(db, device), datetime.now(UTC))
    threshold = float(settings.cv.match_threshold)
    results: list[EventResult] = []
    for ev in data.events:
        if db.scalar(select(CvSighting.id).where(CvSighting.event_id == ev.event_id)):
            results.append(EventResult(event_id=ev.event_id, status="duplicate"))
            continue
        if ev.project_id not in ctx.projects:
            results.append(_reject(ev, "project_not_allowed"))
            continue
        if ev.seen_at > ctx.now + MAX_CLOCK_SKEW or ev.seen_at < ctx.now - MAX_EVENT_AGE:
            results.append(_reject(ev, "invalid_timestamp"))
            continue
        worker = db.scalar(
            select(Worker).where(
                Worker.id == ev.worker_id, Worker.organization_id == device.organization_id
            )
        )
        if worker is None:
            results.append(_reject(ev, "worker_not_found"))
            continue
        day = ev.seen_at.astimezone(tz).date()
        assigned = db.scalar(
            select(func.count())
            .select_from(WorkerAssignment)
            .where(WorkerAssignment.worker_id == worker.id, _assigned_today(ev.project_id, day))
        )
        if not assigned:
            results.append(_reject(ev, "worker_not_assigned"))
            continue
        sighting = CvSighting(
            organization_id=device.organization_id,
            event_id=ev.event_id,
            device_id=device.id,
            project_id=ev.project_id,
            worker_id=worker.id,
            camera_id=ev.camera_id,
            seen_at=ev.seen_at,
            direction=ev.direction,
            id_confidence=Decimal(str(round(ev.id_confidence, 3))),
            liveness=ev.liveness,
            applied=False,
        )
        db.add(sighting)
        if ev.liveness == "failed":
            sighting.note = AttendanceFlag.LIVENESS_FAILED.value
        elif ev.id_confidence < threshold:
            sighting.note = AttendanceFlag.LOW_CONFIDENCE.value
        else:
            _apply(db, ctx, ev, sighting)
        db.flush()
        results.append(EventResult(event_id=ev.event_id, status="accepted"))
    db.commit()
    return AttendanceEventsOut(results=results)


# ---- safety events (cv-spec §6.7) ------------------------------------------------------------
def _upload_bytes(upload: UploadFile) -> UploadFile:
    upload.file.seek(0, 2)
    size = upload.file.tell()
    upload.file.seek(0)
    if size > MAX_SNAPSHOT_BYTES:
        raise AppError("Image too large (max 1 MB)", code="IMAGE_TOO_LARGE", status_code=413)
    return upload


def safety_event(
    db: Session,
    storage: Storage,
    device: CvDevice,
    raw_event: str,
    snapshot: UploadFile,
    face_crop: UploadFile | None,
) -> tuple[SafetyEventOut, bool]:
    try:
        ev = SafetyEvent.model_validate_json(raw_event)
    except ValidationError as exc:
        raise AppError(
            "Invalid event",
            code="VALIDATION_ERROR",
            status_code=422,
            details={"errors": exc.errors(include_url=False, include_context=False)},
        ) from exc
    existing = db.scalar(select(SafetyViolation).where(SafetyViolation.event_id == ev.event_id))
    if existing is not None:
        return SafetyEventOut(
            event_id=ev.event_id, status="duplicate", violation_id=existing.id
        ), False
    _require_project(db, device, ev.project_id)
    now = datetime.now(UTC)
    if ev.detected_at > now + MAX_CLOCK_SKEW or ev.detected_at < now - MAX_EVENT_AGE:
        raise DomainError("detected_at is outside the accepted window", code="INVALID_TIMESTAMP")
    contractor_id = None
    if ev.worker_id is not None:
        w = db.scalar(
            select(Worker).where(
                Worker.id == ev.worker_id, Worker.organization_id == device.organization_id
            )
        )
        if w is None:
            raise NotFound("Worker not found", code="WORKER_NOT_FOUND")
        contractor_id = w.contractor_id
    snap = save_upload(
        db,
        storage,
        organization_id=device.organization_id,
        kind=FileKind.CV_SNAPSHOT,
        upload=_upload_bytes(snapshot),
        uploaded_by=None,
    )
    crop = (
        save_upload(
            db,
            storage,
            organization_id=device.organization_id,
            kind=FileKind.CV_FACE_CROP,
            upload=_upload_bytes(face_crop),
            uploaded_by=None,
        )
        if face_crop is not None
        else None
    )
    v = SafetyViolation(
        organization_id=device.organization_id,
        project_id=ev.project_id,
        worker_id=ev.worker_id,
        contractor_id=contractor_id,
        violation_types=list(dict.fromkeys(ev.violations)),
        detected_at=ev.detected_at,
        source=AttendanceSource.CV.value,
        event_id=ev.event_id,
        device_id=device.id,
        camera_id=ev.camera_id,
        track_id=ev.track_id,
        id_confidence=Decimal(str(round(ev.id_confidence, 3)))
        if ev.id_confidence is not None
        else None,
        ppe_details={k: v.model_dump() for k, v in ev.ppe.items()},
        person_bbox=ev.person_bbox.model_dump(),
        violation_duration_seconds=Decimal(str(round(ev.violation_duration_seconds, 1))),
        snapshot_file_id=snap.id,
        face_crop_file_id=crop.id if crop else None,
    )
    db.add(v)
    db.flush()
    notify_violation(db, v)
    db.commit()
    return SafetyEventOut(event_id=ev.event_id, status="accepted", violation_id=v.id), True


# ---- end of day (BR-ATT-5, BR-ATT-6) ---------------------------------------------------------
def _quantize_half(hours: Decimal) -> Decimal:
    return (hours * 2).to_integral_value(rounding=ROUND_DOWN) / 2


def close_day(db: Session, project: Project, day: date) -> dict[str, int]:
    """Finalize CV attendance for one project/day. Idempotent; manual records untouched."""
    if db.get(CvClosedDay, (project.id, day)) is not None:
        return {"skipped": 1}
    _, settings, tz = _org(db, project.organization_id)
    counts = {"present": 0, "half_day": 0, "absent": 0, "flagged": 0}
    assigned = set(
        db.scalars(select(WorkerAssignment.worker_id).where(_assigned_today(project.id, day)))
    )
    records = {
        r.worker_id: r
        for r in db.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.project_id == project.id, AttendanceRecord.work_date == day
            )
        )
    }
    locked = locked_workers(db, project.id, day, assigned | set(records))
    shift_end = datetime.combine(day, settings.shift_end, tz)
    full, half = settings.full_day_hours, settings.half_day_hours
    brk = Decimal(settings.break_minutes) / 60
    for wid, rec in records.items():
        if rec.source != AttendanceSource.CV.value or wid in locked:
            continue
        flags = [
            f
            for f in rec.flags
            if f in (AttendanceFlag.LOW_CONFIDENCE, AttendanceFlag.LIVENESS_FAILED)
        ]
        if rec.check_in is None or rec.check_out is None:
            # one-sided day: count as present but ask the manager to confirm (BR-ATT-5)
            rec.status = AttendanceStatus.PRESENT.value
            flags.append(
                (
                    AttendanceFlag.MISSING_ENTRY
                    if rec.check_in is None
                    else AttendanceFlag.MISSING_EXIT
                ).value
            )
            if rec.check_in is not None and rec.check_out is None:
                flags.append(AttendanceFlag.SINGLE_SIGHTING.value)
        else:
            span = Decimal((rec.check_out - rec.check_in).total_seconds()) / 3600
            hours = max(Decimal(0), span - brk)  # BR-ATT-4
            if hours >= full:
                rec.status = AttendanceStatus.PRESENT.value
            elif hours >= half:
                rec.status = AttendanceStatus.HALF_DAY.value
            else:
                rec.status = AttendanceStatus.HALF_DAY.value
                flags.append(AttendanceFlag.SHORT_HOURS.value)
            rec.overtime_hours = (
                min(
                    Decimal(24),
                    _quantize_half(Decimal((rec.check_out - shift_end).total_seconds()) / 3600),
                )
                if rec.check_out > shift_end
                else Decimal(0)
            )
        rec.flags = sorted(set(flags))
        counts["flagged"] += bool(rec.flags)
        counts[rec.status] += 1
    is_work_day = day.weekday() in settings.work_days
    if is_work_day:
        for wid in assigned - set(records) - locked:
            db.add(
                AttendanceRecord(
                    organization_id=project.organization_id,
                    project_id=project.id,
                    worker_id=wid,
                    work_date=day,
                    status=AttendanceStatus.ABSENT.value,
                    source=AttendanceSource.CV.value,
                    flags=[],
                )
            )
            counts["absent"] += 1
    db.add(
        CvClosedDay(organization_id=project.organization_id, project_id=project.id, work_date=day)
    )
    db.commit()
    return counts


def close_pending_days(db: Session) -> int:
    """Close every finished day (last week) of every CV-enabled project. Safe to run often."""
    closed = 0
    projects = list(
        db.scalars(
            select(Project).where(Project.cv_enabled.is_(True), Project.archived_at.is_(None))
        )
    )
    for p in projects:
        _, _, tz = _org(db, p.organization_id)
        today = datetime.now(tz).date()
        start = max(p.start_date, today - timedelta(days=CATCH_UP_DAYS))
        done = set(
            db.scalars(
                select(CvClosedDay.work_date).where(
                    CvClosedDay.project_id == p.id, CvClosedDay.work_date >= start
                )
            )
        )
        day = start
        while day < today:
            if day not in done:
                close_day(db, p, day)
                closed += 1
            day += timedelta(days=1)
    return closed
