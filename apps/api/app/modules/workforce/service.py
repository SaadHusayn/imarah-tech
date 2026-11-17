import uuid
from datetime import UTC, date, datetime

from fastapi import UploadFile
from sqlalchemy import Select, and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.common.enums import ContractStatus, FileKind, Role, Trade, WorkerStatus
from app.common.repository import TenantRepository
from app.common.validators import raise_conflict_from
from app.core.errors import DomainError, Forbidden, NotFound
from app.core.pagination import PageParams, paginate
from app.core.storage import Storage
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contract, Contractor
from app.modules.files.models import StoredFile
from app.modules.files.service import save_upload
from app.modules.orgs.service import org_today
from app.modules.projects.access import get_project, project_ids_for
from app.modules.projects.models import Project
from app.modules.workforce.models import Worker, WorkerAssignment, WorkerWageRate
from app.modules.workforce.schemas import (
    AssignmentCreate,
    AssignmentInfo,
    AssignmentOut,
    WageInfo,
    WageRateCreate,
    WorkerCreate,
    WorkerLimitedOut,
    WorkerOut,
    WorkerUpdate,
)

_WORKER_CONFLICTS = {
    "uq_workers_org_cnic": ("CNIC_TAKEN", "A worker with this CNIC already exists")
}
_ASSIGNMENT_CONFLICTS = {
    "ex_worker_assignments_no_overlap": (
        "ASSIGNMENT_OVERLAP",
        "Worker is already assigned to a project during these dates",
    )
}
_WAGE_CONFLICTS = {
    "uq_wage_rates_worker_effective": (
        "WAGE_RATE_EXISTS",
        "A wage rate already starts on this date",
    )
}


class WorkerRepository(TenantRepository[Worker]):
    model = Worker
    not_found_message = "Worker not found"


class AssignmentRepository(TenantRepository[WorkerAssignment]):
    model = WorkerAssignment
    not_found_message = "Assignment not found"


class WageRateRepository(TenantRepository[WorkerWageRate]):
    model = WorkerWageRate


# ---- helpers ----------------------------------------------------------------
def rate_on(db: Session, worker_id: uuid.UUID, day: date) -> WorkerWageRate | None:
    """Wage in force on ``day``: the latest rate with effective_from <= day (BR-PAY-2)."""
    return db.scalar(
        select(WorkerWageRate)
        .where(WorkerWageRate.worker_id == worker_id, WorkerWageRate.effective_from <= day)
        .order_by(WorkerWageRate.effective_from.desc())
        .limit(1)
    )


def _active_on(day: date) -> object:
    return and_(
        WorkerAssignment.start_date <= day,
        or_(WorkerAssignment.end_date.is_(None), WorkerAssignment.end_date >= day),
    )


def assignment_on(db: Session, worker_id: uuid.UUID, day: date) -> AssignmentInfo | None:
    row = db.execute(
        select(WorkerAssignment, Project.code, Project.name)
        .join(Project, Project.id == WorkerAssignment.project_id)
        .where(WorkerAssignment.worker_id == worker_id, _active_on(day))  # type: ignore[arg-type]
    ).first()
    if row is None:
        return None
    a, code, name = row
    return AssignmentInfo(
        assignment_id=a.id,
        project_id=a.project_id,
        project_code=code,
        project_name=name,
        start_date=a.start_date,
        end_date=a.end_date,
    )


def _photo_urls(db: Session, storage: Storage, w: Worker) -> tuple[str | None, str | None]:
    if w.photo_file_id is None:
        return None, None
    f = db.get(StoredFile, w.photo_file_id)
    if f is None:
        return None, None
    thumb = storage.presigned_get_url(f.thumbnail_key) if f.thumbnail_key else None
    return storage.presigned_get_url(f.storage_key), thumb


def _contractor_names(db: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    return dict(
        db.execute(select(Contractor.id, Contractor.name).where(Contractor.id.in_(ids))).all()
    )


def to_out(
    db: Session, storage: Storage, w: Worker, today: date, names: dict[uuid.UUID, str] | None = None
) -> WorkerOut:
    names = names if names is not None else _contractor_names(db, {w.contractor_id} - {None})  # type: ignore[arg-type]
    wage = rate_on(db, w.id, today)
    photo, thumb = _photo_urls(db, storage, w)
    return WorkerOut(
        id=w.id,
        full_name=w.full_name,
        father_name=w.father_name,
        cnic=w.cnic,
        phone=w.phone,
        contractor_id=w.contractor_id,
        contractor_name=names.get(w.contractor_id) if w.contractor_id else None,
        trade=Trade(w.trade),
        skill_level=w.skill_level,
        emergency_contact_name=w.emergency_contact_name,
        emergency_contact_phone=w.emergency_contact_phone,
        address=w.address,
        join_date=w.join_date,
        status=WorkerStatus(w.status),
        payment_account_type=w.payment_account_type,
        payment_account_number=w.payment_account_number,
        biometric_consent=w.biometric_consent,
        photo_file_id=w.photo_file_id,
        photo_url=photo,
        photo_thumb_url=thumb,
        current_wage=(
            WageInfo(wage_type=wage.wage_type, rate=wage.rate, effective_from=wage.effective_from)
            if wage
            else None
        ),
        current_assignment=assignment_on(db, w.id, today),
        created_at=w.created_at,
    )


def to_limited(
    db: Session, storage: Storage, w: Worker, today: date, names: dict[uuid.UUID, str]
) -> WorkerLimitedOut:
    _, thumb = _photo_urls(db, storage, w)
    return WorkerLimitedOut(
        id=w.id,
        full_name=w.full_name,
        contractor_name=names.get(w.contractor_id) if w.contractor_id else None,
        trade=Trade(w.trade),
        skill_level=w.skill_level,
        status=WorkerStatus(w.status),
        photo_thumb_url=thumb,
        current_assignment=assignment_on(db, w.id, today),
    )


# ---- scope ------------------------------------------------------------------
def _scoped(db: Session, user: CurrentUser, today: date) -> Select[Worker]:
    stmt = WorkerRepository(db, user.org_id).query()
    if user.role == Role.CONTRACTOR:
        stmt = stmt.where(Worker.contractor_id == user.contractor_id)
    elif user.role == Role.VIEWER:
        ids = project_ids_for(db, user) or set()
        on_projects = select(WorkerAssignment.worker_id).where(
            WorkerAssignment.project_id.in_(ids),
            _active_on(today),  # type: ignore[arg-type]
        )
        stmt = stmt.where(Worker.id.in_(on_projects))
    # OA and SM see every worker in the org (SM needs the pool to assign people).
    return stmt


def _worker_for(db: Session, user: CurrentUser, worker_id: uuid.UUID, *, write: bool) -> Worker:
    if write and user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot change workers")
    today = org_today(db, user.org_id)
    w = db.scalar(_scoped(db, user, today).where(Worker.id == worker_id))
    if w is None:
        raise NotFound("Worker not found")
    return w


# ---- queries ----------------------------------------------------------------
def list_workers(
    db: Session,
    storage: Storage,
    user: CurrentUser,
    params: PageParams,
    *,
    q: str | None = None,
    contractor_id: uuid.UUID | None = None,
    direct_only: bool = False,
    project_id: uuid.UUID | None = None,
    assigned_on: date | None = None,
    trade: Trade | None = None,
    status: WorkerStatus | None = None,
) -> tuple[list[WorkerOut] | list[WorkerLimitedOut], int]:
    today = org_today(db, user.org_id)
    stmt = _scoped(db, user, today)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Worker.full_name.ilike(like), Worker.cnic.ilike(like), Worker.phone.ilike(like))
        )
    if contractor_id:
        stmt = stmt.where(Worker.contractor_id == contractor_id)
    if direct_only:
        stmt = stmt.where(Worker.contractor_id.is_(None))
    if trade:
        stmt = stmt.where(Worker.trade == trade.value)
    if status:
        stmt = stmt.where(Worker.status == status.value)
    if project_id:
        get_project(db, user, project_id)
        day = assigned_on or today
        on_project = select(WorkerAssignment.worker_id).where(
            WorkerAssignment.project_id == project_id,
            _active_on(day),  # type: ignore[arg-type]
        )
        stmt = stmt.where(Worker.id.in_(on_project))
    rows, total = paginate(db, stmt.order_by(Worker.full_name), params)
    names = _contractor_names(db, {w.contractor_id for w in rows if w.contractor_id})
    if user.role == Role.VIEWER:
        return [to_limited(db, storage, w, today, names) for w in rows], total
    return [to_out(db, storage, w, today, names) for w in rows], total


def get_worker(
    db: Session, storage: Storage, user: CurrentUser, worker_id: uuid.UUID
) -> WorkerOut | WorkerLimitedOut:
    w = _worker_for(db, user, worker_id, write=False)
    today = org_today(db, user.org_id)
    if user.role == Role.VIEWER:
        return to_limited(db, storage, w, today, _contractor_names(db, {w.contractor_id} - {None}))  # type: ignore[arg-type]
    return to_out(db, storage, w, today)


# ---- writes -----------------------------------------------------------------
def _check_contractor(db: Session, user: CurrentUser, contractor_id: uuid.UUID | None) -> None:
    if contractor_id is None:
        return
    c = db.scalar(
        select(Contractor).where(
            Contractor.id == contractor_id,
            Contractor.organization_id == user.org_id,
            Contractor.archived_at.is_(None),
        )
    )
    if c is None:
        raise DomainError("Contractor not found", code="CONTRACTOR_NOT_FOUND")


def create_worker(
    db: Session, storage: Storage, user: CurrentUser, data: WorkerCreate
) -> WorkerOut:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot add workers")
    fields = data.model_dump(mode="python", exclude={"wage_type", "rate"})
    if user.role == Role.CONTRACTOR:
        fields["contractor_id"] = user.contractor_id  # employer manages own workers (D-012)
    _check_contractor(db, user, fields["contractor_id"])
    if fields["biometric_consent"]:
        fields["biometric_consent_at"] = datetime.now(UTC)
    w = Worker(**fields)
    try:
        WorkerRepository(db, user.org_id).add(w, actor_id=user.id)
        WageRateRepository(db, user.org_id).add(
            WorkerWageRate(
                worker_id=w.id,
                wage_type=data.wage_type.value,
                rate=data.rate,
                effective_from=data.join_date,
            ),
            actor_id=user.id,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _WORKER_CONFLICTS)
    db.refresh(w)
    return to_out(db, storage, w, org_today(db, user.org_id))


def update_worker(
    db: Session, storage: Storage, user: CurrentUser, worker_id: uuid.UUID, data: WorkerUpdate
) -> WorkerOut:
    w = _worker_for(db, user, worker_id, write=True)
    fields = data.model_dump(exclude_unset=True, mode="python")
    if "contractor_id" in fields:
        if user.role == Role.CONTRACTOR:
            raise Forbidden("Contractors cannot move workers to another employer")
        _check_contractor(db, user, fields["contractor_id"])
    if "biometric_consent" in fields and fields["biometric_consent"] is not None:
        if fields["biometric_consent"] and not w.biometric_consent:
            w.biometric_consent_at = datetime.now(UTC)
        elif not fields["biometric_consent"]:
            w.biometric_consent_at = None
    required = {
        "full_name",
        "cnic",
        "trade",
        "skill_level",
        "join_date",
        "status",
        "biometric_consent",
    }
    for k, v in fields.items():
        if v is None and k in required:
            continue
        setattr(w, k, v)
    w.updated_by = user.id
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _WORKER_CONFLICTS)
    db.refresh(w)
    return to_out(db, storage, w, org_today(db, user.org_id))


def archive_worker(db: Session, user: CurrentUser, worker_id: uuid.UUID) -> None:
    w = _worker_for(db, user, worker_id, write=True)
    today = org_today(db, user.org_id)
    # Close any open/future assignment so the worker drops off attendance sheets.
    for a in db.scalars(
        select(WorkerAssignment).where(
            WorkerAssignment.worker_id == w.id,
            or_(WorkerAssignment.end_date.is_(None), WorkerAssignment.end_date >= today),
        )
    ):
        if a.start_date > today:
            db.delete(a)
        else:
            a.end_date = today
    w.status = WorkerStatus.LEFT.value
    WorkerRepository(db, user.org_id).archive(w, actor_id=user.id)
    db.commit()


def set_photo(
    db: Session, storage: Storage, user: CurrentUser, worker_id: uuid.UUID, upload: UploadFile
) -> WorkerOut:
    w = _worker_for(db, user, worker_id, write=True)
    f = save_upload(
        db,
        storage,
        organization_id=user.org_id,
        kind=FileKind.WORKER_PHOTO,
        upload=upload,
        uploaded_by=user.id,
    )
    w.photo_file_id = f.id
    w.photo_updated_at = datetime.now(UTC)
    w.updated_by = user.id
    db.commit()
    db.refresh(w)
    return to_out(db, storage, w, org_today(db, user.org_id))


# ---- wage rates -------------------------------------------------------------
def list_wage_rates(db: Session, user: CurrentUser, worker_id: uuid.UUID) -> list[WorkerWageRate]:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot see wages")
    _worker_for(db, user, worker_id, write=False)
    return list(
        db.scalars(
            select(WorkerWageRate)
            .where(WorkerWageRate.worker_id == worker_id)
            .order_by(WorkerWageRate.effective_from.desc())
        )
    )


def add_wage_rate(
    db: Session, user: CurrentUser, worker_id: uuid.UUID, data: WageRateCreate
) -> WorkerWageRate:
    _worker_for(db, user, worker_id, write=True)
    r = WorkerWageRate(worker_id=worker_id, **data.model_dump(mode="python"))
    try:
        WageRateRepository(db, user.org_id).add(r, actor_id=user.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _WAGE_CONFLICTS)
    db.refresh(r)
    return r


# ---- assignments ------------------------------------------------------------
def _assignment_out(db: Session, a: WorkerAssignment) -> AssignmentOut:
    p = db.get(Project, a.project_id)
    assert p is not None
    return AssignmentOut(
        id=a.id,
        worker_id=a.worker_id,
        project_id=a.project_id,
        project_code=p.code,
        project_name=p.name,
        start_date=a.start_date,
        end_date=a.end_date,
        created_at=a.created_at,
    )


def list_assignments(db: Session, user: CurrentUser, worker_id: uuid.UUID) -> list[AssignmentOut]:
    _worker_for(db, user, worker_id, write=False)
    rows = db.scalars(
        select(WorkerAssignment)
        .where(WorkerAssignment.worker_id == worker_id)
        .order_by(WorkerAssignment.start_date.desc())
    )
    return [_assignment_out(db, a) for a in rows]


def _check_can_assign(db: Session, user: CurrentUser, project_id: uuid.UUID) -> Project:
    if user.role == Role.CONTRACTOR:
        project = get_project(db, user, project_id)  # visible via any non-cancelled contract
        active = db.scalar(
            select(Contract.id).where(
                Contract.project_id == project_id,
                Contract.contractor_id == user.contractor_id,
                Contract.status == ContractStatus.ACTIVE.value,
                Contract.archived_at.is_(None),
            )
        )
        if active is None:
            raise DomainError(
                "You need an active contract on this project to assign workers",
                code="CONTRACT_REQUIRED",
            )
        return project
    return get_project(db, user, project_id, write=True)


def create_assignment(
    db: Session, user: CurrentUser, worker_id: uuid.UUID, data: AssignmentCreate
) -> AssignmentOut:
    w = _worker_for(db, user, worker_id, write=True)
    if w.status != WorkerStatus.ACTIVE.value:
        raise DomainError("Only active workers can be assigned", code="WORKER_NOT_ACTIVE")
    project = _check_can_assign(db, user, data.project_id)
    if data.start_date < project.start_date:
        raise DomainError("Assignment cannot start before the project starts", code="INVALID_DATES")
    a = WorkerAssignment(worker_id=worker_id, **data.model_dump(mode="python"))
    try:
        AssignmentRepository(db, user.org_id).add(a, actor_id=user.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _ASSIGNMENT_CONFLICTS)
    db.refresh(a)
    return _assignment_out(db, a)


def end_assignment(
    db: Session, user: CurrentUser, assignment_id: uuid.UUID, end_date: date | None
) -> AssignmentOut:
    a = AssignmentRepository(db, user.org_id).get_or_404(assignment_id)
    _worker_for(db, user, a.worker_id, write=True)
    if user.role == Role.CONTRACTOR:
        get_project(db, user, a.project_id)
    else:
        get_project(db, user, a.project_id, write=True)
    if end_date is not None and end_date < a.start_date:
        raise DomainError("End date must be on or after the start date", code="INVALID_DATES")
    a.end_date = end_date
    a.updated_by = user.id
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _ASSIGNMENT_CONFLICTS)
    db.refresh(a)
    return _assignment_out(db, a)
