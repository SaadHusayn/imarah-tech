"""Insurance policies (INS-01…05, BR-INS-1).

Worker policies are managed by the worker's employer side (OA/SM for any worker,
contractor for own crew, D-012); project policies by OA and member site managers.
Status is computed from dates and the org's expiry window, never stored.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import UploadFile
from sqlalchemy import and_, delete, false, func, or_, select
from sqlalchemy.orm import Session

from app.common.enums import FileKind, InsuranceScope, PolicyStatus, Role, Trade
from app.core.errors import DomainError, Forbidden, NotFound
from app.core.pagination import PageParams, paginate
from app.core.storage import Storage
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contractor
from app.modules.files.service import save_upload
from app.modules.insurance.models import InsurancePolicy, InsurancePolicyWorker
from app.modules.insurance.schemas import PolicyCreate, PolicyOut, PolicyUpdate, WorkerBrief
from app.modules.orgs.schemas import OrgSettings
from app.modules.orgs.service import get_org, org_today
from app.modules.projects.access import get_project, project_ids_for
from app.modules.projects.models import Project, ProjectMember
from app.modules.workforce.models import Worker, WorkerAssignment


def status_of(start: date, end: date, today: date, window_days: int) -> PolicyStatus:
    """BR-INS-1."""
    if today < start:
        return PolicyStatus.UPCOMING
    if end < today:
        return PolicyStatus.EXPIRED
    if (end - today).days <= window_days:
        return PolicyStatus.EXPIRING_SOON
    return PolicyStatus.ACTIVE


def _status_filter(status: PolicyStatus, today: date, window: int) -> Any:
    edge = today + timedelta(days=window)
    P = InsurancePolicy
    return {
        PolicyStatus.UPCOMING: P.start_date > today,
        PolicyStatus.EXPIRED: P.end_date < today,
        PolicyStatus.EXPIRING_SOON: and_(
            P.start_date <= today, P.end_date >= today, P.end_date <= edge
        ),
        PolicyStatus.ACTIVE: and_(P.start_date <= today, P.end_date > edge),
    }[status]


def _window(db: Session, org_id: uuid.UUID) -> int:
    return OrgSettings.from_db(get_org(db, org_id).settings).insurance_expiry_days


# ---- scope ------------------------------------------------------------------------
def _visible(db: Session, user: CurrentUser) -> Any:
    """SQL condition: policies this user may read."""
    P = InsurancePolicy
    if user.role == Role.ORG_ADMIN:
        return P.organization_id == user.org_id
    project_ids = project_ids_for(db, user) or set()
    project_cond = (
        and_(P.scope == "project", P.project_id.in_(project_ids)) if project_ids else false()
    )
    if user.role == Role.SITE_MANAGER:
        return or_(P.scope == "worker", project_cond)
    if user.role == Role.CONTRACTOR:
        own = select(Worker.id).where(Worker.contractor_id == user.contractor_id)
        return or_(and_(P.scope == "worker", P.worker_id.in_(own)), project_cond)
    return project_cond  # viewer: project policies on assigned projects


def _can_edit(db: Session, user: CurrentUser, p: InsurancePolicy) -> bool:
    if user.role == Role.ORG_ADMIN:
        return True
    if p.scope == InsuranceScope.WORKER.value:
        if user.role == Role.SITE_MANAGER:
            return True
        if user.role == Role.CONTRACTOR:
            w = db.get(Worker, p.worker_id)
            return bool(w and w.contractor_id == user.contractor_id)
        return False
    if user.role == Role.SITE_MANAGER and p.project_id is not None:
        return (
            db.scalar(
                select(ProjectMember.user_id).where(
                    ProjectMember.project_id == p.project_id, ProjectMember.user_id == user.id
                )
            )
            is not None
        )
    return False


def _check_target(
    db: Session,
    user: CurrentUser,
    scope: InsuranceScope,
    worker_id: uuid.UUID | None,
    project_id: uuid.UUID | None,
) -> None:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot change insurance")
    if scope == InsuranceScope.WORKER:
        w = db.scalar(
            select(Worker).where(
                Worker.id == worker_id,
                Worker.organization_id == user.org_id,
                Worker.archived_at.is_(None),
            )
        )
        if w is None or (user.role == Role.CONTRACTOR and w.contractor_id != user.contractor_id):
            raise NotFound("Worker not found")
    else:
        if user.role == Role.CONTRACTOR:
            raise Forbidden("Project insurance is managed by the organization")
        assert project_id is not None
        get_project(db, user, project_id, write=True)


# ---- outputs ----------------------------------------------------------------------
def _out(db: Session, user: CurrentUser, p: InsurancePolicy, today: date, window: int) -> PolicyOut:
    worker = db.get(Worker, p.worker_id) if p.worker_id else None
    project = db.get(Project, p.project_id) if p.project_id else None
    covered = (
        db.scalar(
            select(func.count())
            .select_from(InsurancePolicyWorker)
            .where(InsurancePolicyWorker.policy_id == p.id)
        )
        or 0
        if p.scope == "project"
        else 0
    )
    return PolicyOut(
        id=p.id,
        scope=p.scope,
        worker_id=p.worker_id,
        worker_name=worker.full_name if worker else None,
        project_id=p.project_id,
        project_code=project.code if project else None,
        project_name=project.name if project else None,
        policy_type=p.policy_type,
        provider=p.provider,
        policy_number=p.policy_number,
        coverage_amount=p.coverage_amount,
        premium_amount=p.premium_amount,
        start_date=p.start_date,
        end_date=p.end_date,
        status=status_of(p.start_date, p.end_date, today, window),
        days_to_expiry=(p.end_date - today).days,
        document_file_id=p.document_file_id,
        notes=p.notes,
        covered_worker_count=covered,
        can_edit=_can_edit(db, user, p),
        created_at=p.created_at,
    )


def _policy_for(
    db: Session, user: CurrentUser, policy_id: uuid.UUID, *, write: bool = False
) -> InsurancePolicy:
    p = db.scalar(
        select(InsurancePolicy).where(
            InsurancePolicy.id == policy_id,
            InsurancePolicy.organization_id == user.org_id,
            InsurancePolicy.archived_at.is_(None),
            _visible(db, user),
        )
    )
    if p is None:
        raise NotFound("Policy not found")
    if write and not _can_edit(db, user, p):
        raise Forbidden("You can view this policy but not change it")
    return p


# ---- queries ----------------------------------------------------------------------
def list_policies(
    db: Session,
    user: CurrentUser,
    params: PageParams,
    *,
    scope: InsuranceScope | None = None,
    project_id: uuid.UUID | None = None,
    worker_id: uuid.UUID | None = None,
    status: PolicyStatus | None = None,
) -> tuple[list[PolicyOut], int]:
    today, window = org_today(db, user.org_id), _window(db, user.org_id)
    P = InsurancePolicy
    stmt = select(P).where(
        P.organization_id == user.org_id, P.archived_at.is_(None), _visible(db, user)
    )
    if scope:
        stmt = stmt.where(P.scope == scope.value)
    if project_id:
        stmt = stmt.where(P.project_id == project_id)
    if worker_id:
        # own policies + project group policies that list this worker
        group = select(InsurancePolicyWorker.policy_id).where(
            InsurancePolicyWorker.worker_id == worker_id
        )
        stmt = stmt.where(or_(P.worker_id == worker_id, P.id.in_(group)))
    if status:
        stmt = stmt.where(_status_filter(status, today, window))
    rows, total = paginate(db, stmt.order_by(P.end_date, P.created_at), params)
    return [_out(db, user, p, today, window) for p in rows], total


def get_policy(db: Session, user: CurrentUser, policy_id: uuid.UUID) -> PolicyOut:
    return _out(
        db,
        user,
        _policy_for(db, user, policy_id),
        org_today(db, user.org_id),
        _window(db, user.org_id),
    )


# ---- commands ---------------------------------------------------------------------
def create_policy(db: Session, user: CurrentUser, data: PolicyCreate) -> PolicyOut:
    _check_target(db, user, data.scope, data.worker_id, data.project_id)
    p = InsurancePolicy(
        organization_id=user.org_id,
        created_by=user.id,
        **data.model_dump(mode="python"),
    )
    p.provider, p.policy_number = p.provider.strip(), p.policy_number.strip()
    db.add(p)
    db.commit()
    db.refresh(p)
    return get_policy(db, user, p.id)


def update_policy(
    db: Session, user: CurrentUser, policy_id: uuid.UUID, data: PolicyUpdate
) -> PolicyOut:
    p = _policy_for(db, user, policy_id, write=True)
    for k, v in data.model_dump(exclude_unset=True, mode="python").items():
        if v is None and k in {
            "policy_type",
            "provider",
            "policy_number",
            "start_date",
            "end_date",
        }:
            continue
        setattr(p, k, v)
    if p.end_date < p.start_date:
        raise DomainError("End date must be on or after the start date", code="INVALID_DATES")
    p.updated_by = user.id
    db.commit()
    return get_policy(db, user, p.id)


def archive_policy(db: Session, user: CurrentUser, policy_id: uuid.UUID) -> None:
    p = _policy_for(db, user, policy_id, write=True)
    p.archived_at = datetime.now(UTC)
    p.archived_by = user.id
    db.commit()


def set_document(
    db: Session, storage: Storage, user: CurrentUser, policy_id: uuid.UUID, upload: UploadFile
) -> PolicyOut:
    p = _policy_for(db, user, policy_id, write=True)
    f = save_upload(
        db,
        storage,
        organization_id=user.org_id,
        kind=FileKind.INSURANCE_DOC,
        upload=upload,
        uploaded_by=user.id,
        allow_pdf=True,
    )
    p.document_file_id = f.id
    p.updated_by = user.id
    db.commit()
    return get_policy(db, user, p.id)


def _brief(db: Session, worker_ids: list[uuid.UUID] | Any) -> list[WorkerBrief]:
    rows = db.execute(
        select(Worker.id, Worker.full_name, Worker.trade, Contractor.name)
        .outerjoin(Contractor, Contractor.id == Worker.contractor_id)
        .where(Worker.id.in_(worker_ids))
        .order_by(Worker.full_name)
    ).all()
    return [
        WorkerBrief(worker_id=i, full_name=n, trade=Trade(t), contractor_name=c)
        for i, n, t, c in rows
    ]


def covered_workers(db: Session, user: CurrentUser, policy_id: uuid.UUID) -> list[WorkerBrief]:
    p = _policy_for(db, user, policy_id)
    if p.scope != "project":
        return []
    ids = select(InsurancePolicyWorker.worker_id).where(InsurancePolicyWorker.policy_id == p.id)
    return _brief(db, ids)


def set_covered_workers(
    db: Session, user: CurrentUser, policy_id: uuid.UUID, worker_ids: list[uuid.UUID]
) -> list[WorkerBrief]:
    p = _policy_for(db, user, policy_id, write=True)
    if p.scope != "project":
        raise DomainError("Only project policies cover a group of workers", code="NOT_GROUP_POLICY")
    wanted = set(worker_ids)
    valid = set(
        db.scalars(
            select(Worker.id).where(Worker.id.in_(wanted), Worker.organization_id == user.org_id)
        )
    )
    if wanted - valid:
        raise DomainError("Some workers were not found", code="WORKER_NOT_FOUND")
    db.execute(delete(InsurancePolicyWorker).where(InsurancePolicyWorker.policy_id == p.id))
    for wid in wanted:
        db.add(InsurancePolicyWorker(organization_id=user.org_id, policy_id=p.id, worker_id=wid))
    db.commit()
    return covered_workers(db, user, policy_id)


def uninsured_workers(db: Session, user: CurrentUser, project_id: uuid.UUID) -> list[WorkerBrief]:
    """Workers on the project today with no policy in force covering them (INS-05)."""
    if user.role not in (Role.ORG_ADMIN, Role.SITE_MANAGER):
        raise Forbidden("Only admins and site managers can see this list")
    get_project(db, user, project_id)
    today = org_today(db, user.org_id)
    P = InsurancePolicy
    in_force = and_(P.archived_at.is_(None), P.start_date <= today, P.end_date >= today)
    own = select(P.worker_id).where(in_force, P.scope == "worker")
    group = (
        select(InsurancePolicyWorker.worker_id)
        .join(P, P.id == InsurancePolicyWorker.policy_id)
        .where(in_force, P.scope == "project")
    )
    on_site = select(WorkerAssignment.worker_id).where(
        WorkerAssignment.project_id == project_id,
        WorkerAssignment.start_date <= today,
        or_(WorkerAssignment.end_date.is_(None), WorkerAssignment.end_date >= today),
    )
    ids = select(Worker.id).where(
        Worker.id.in_(on_site),
        Worker.id.not_in(own),
        Worker.id.not_in(group),
        Worker.archived_at.is_(None),
    )
    return _brief(db, ids)
