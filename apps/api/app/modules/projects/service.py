import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.common.audit import record_audit
from app.common.enums import ContractStatus, ProjectStatus, Role, TaskStatus
from app.common.repository import TenantRepository
from app.common.validators import raise_conflict_from
from app.core.errors import DomainError, NotFound
from app.core.pagination import PageParams, paginate
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contract
from app.modules.orgs.service import org_today
from app.modules.projects.access import get_project, project_ids_for
from app.modules.projects.models import (
    Milestone,
    Project,
    ProjectMember,
    ProjectPpeRequirement,
    Task,
)
from app.modules.projects.schemas import (
    MemberOut,
    MilestoneCreate,
    MilestoneList,
    MilestoneOut,
    MilestoneUpdate,
    ProjectCreate,
    ProjectUpdate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)
from app.modules.users.models import User

_PROJECT_CONFLICTS = {"uq_projects_org_code": ("PROJECT_CODE_TAKEN", "Project code already in use")}


class ProjectRepository(TenantRepository[Project]):
    model = Project
    not_found_message = "Project not found"


class MilestoneRepository(TenantRepository[Milestone]):
    model = Milestone
    not_found_message = "Milestone not found"


class TaskRepository(TenantRepository[Task]):
    model = Task
    not_found_message = "Task not found"


# ---- projects ---------------------------------------------------------------
def list_projects(
    db: Session,
    user: CurrentUser,
    params: PageParams,
    *,
    status: ProjectStatus | None = None,
    q: str | None = None,
) -> tuple[list[Project], int]:
    stmt = ProjectRepository(db, user.org_id).query()
    ids = project_ids_for(db, user)
    if ids is not None:
        stmt = stmt.where(Project.id.in_(ids))
    if status is not None:
        stmt = stmt.where(Project.status == status.value)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Project.name.ilike(like), Project.code.ilike(like), Project.client_name.ilike(like))
        )
    return paginate(db, stmt.order_by(Project.start_date.desc(), Project.name), params)


def create_project(db: Session, user: CurrentUser, data: ProjectCreate) -> Project:
    project = Project(**data.model_dump())
    try:
        ProjectRepository(db, user.org_id).add(project, actor_id=user.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _PROJECT_CONFLICTS)
    db.refresh(project)
    return project


def update_project(
    db: Session, user: CurrentUser, project_id: uuid.UUID, data: ProjectUpdate
) -> Project:
    project = get_project(db, user, project_id, write=True)
    fields = data.model_dump(exclude_unset=True)
    for k, v in fields.items():
        setattr(project, k, v)
    if project.expected_end_date < project.start_date:
        raise DomainError(
            "Expected end date must be on or after the start date", code="INVALID_DATES"
        )
    if project.actual_end_date and project.actual_end_date < project.start_date:
        raise DomainError(
            "Actual end date must be on or after the start date", code="INVALID_DATES"
        )
    project.updated_by = user.id
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _PROJECT_CONFLICTS)
    db.refresh(project)
    return project


def archive_project(db: Session, user: CurrentUser, project_id: uuid.UUID) -> None:
    project = get_project(db, user, project_id, write=True)
    ProjectRepository(db, user.org_id).archive(project, actor_id=user.id)
    record_audit(
        db,
        organization_id=user.org_id,
        actor_user_id=user.id,
        entity_type="project",
        entity_id=project.id,
        action="archive",
    )
    db.commit()


# ---- members ----------------------------------------------------------------
def list_members(db: Session, user: CurrentUser, project_id: uuid.UUID) -> list[MemberOut]:
    get_project(db, user, project_id)
    rows = db.execute(
        select(User)
        .join(ProjectMember, ProjectMember.user_id == User.id)
        .where(ProjectMember.project_id == project_id, ProjectMember.organization_id == user.org_id)
        .order_by(User.full_name)
    ).scalars()
    return [
        MemberOut(
            user_id=u.id,
            full_name=u.full_name,
            email=u.email,
            role=Role(u.role),
            is_active=u.is_active,
        )
        for u in rows
    ]


def set_members(
    db: Session, user: CurrentUser, project_id: uuid.UUID, user_ids: list[uuid.UUID]
) -> list[MemberOut]:
    get_project(db, user, project_id, write=True)
    wanted = set(user_ids)
    if wanted:
        valid = set(
            db.scalars(
                select(User.id).where(
                    User.id.in_(wanted),
                    User.organization_id == user.org_id,
                    User.archived_at.is_(None),
                    User.role.in_([Role.SITE_MANAGER.value, Role.VIEWER.value]),
                )
            )
        )
        invalid = wanted - valid
        if invalid:
            raise DomainError(
                "Only site managers and viewers of this organization can be project members",
                code="INVALID_MEMBERS",
                details={"user_ids": sorted(str(i) for i in invalid)},
            )
    current = set(
        db.scalars(select(ProjectMember.user_id).where(ProjectMember.project_id == project_id))
    )
    to_remove = current - wanted
    if to_remove:
        db.execute(
            delete(ProjectMember).where(
                ProjectMember.project_id == project_id, ProjectMember.user_id.in_(to_remove)
            )
        )
    for uid in wanted - current:
        db.add(
            ProjectMember(
                organization_id=user.org_id, project_id=project_id, user_id=uid, created_by=user.id
            )
        )
    if current != wanted:
        record_audit(
            db,
            organization_id=user.org_id,
            actor_user_id=user.id,
            entity_type="project",
            entity_id=project_id,
            action="members_change",
            before={"user_ids": sorted(str(i) for i in current)},
            after={"user_ids": sorted(str(i) for i in wanted)},
        )
    db.commit()
    return list_members(db, user, project_id)


# ---- PPE requirements -------------------------------------------------------
def get_ppe(db: Session, user: CurrentUser, project_id: uuid.UUID) -> list[str]:
    get_project(db, user, project_id)
    return list(
        db.scalars(
            select(ProjectPpeRequirement.item).where(ProjectPpeRequirement.project_id == project_id)
        )
    )


def set_ppe(db: Session, user: CurrentUser, project_id: uuid.UUID, items: list[str]) -> list[str]:
    get_project(db, user, project_id, write=True)
    db.execute(delete(ProjectPpeRequirement).where(ProjectPpeRequirement.project_id == project_id))
    for item in items:
        db.add(ProjectPpeRequirement(organization_id=user.org_id, project_id=project_id, item=item))
    db.commit()
    return get_ppe(db, user, project_id)


# ---- milestones -------------------------------------------------------------
def _weights_total(db: Session, project_id: uuid.UUID, exclude: uuid.UUID | None = None) -> Decimal:
    stmt = select(func.coalesce(func.sum(Milestone.weight_pct), 0)).where(
        Milestone.project_id == project_id, Milestone.archived_at.is_(None)
    )
    if exclude is not None:
        stmt = stmt.where(Milestone.id != exclude)
    return Decimal(db.scalar(stmt) or 0)


def _check_weight(
    db: Session, project_id: uuid.UUID, new_weight: Decimal, exclude: uuid.UUID | None = None
) -> None:
    total = _weights_total(db, project_id, exclude) + new_weight
    if total > 100:
        raise DomainError(
            f"Milestone weights would total {total}%; the maximum is 100%",
            code="MILESTONE_WEIGHTS_INVALID",
            details={"total": str(total)},
        )


def list_milestones(db: Session, user: CurrentUser, project_id: uuid.UUID) -> MilestoneList:
    get_project(db, user, project_id)
    counts = dict(
        db.execute(
            select(Task.milestone_id, func.count())
            .where(Task.project_id == project_id, Task.archived_at.is_(None))
            .group_by(Task.milestone_id)
        ).all()
    )
    rows = db.scalars(
        MilestoneRepository(db, user.org_id)
        .query()
        .where(Milestone.project_id == project_id)
        .order_by(Milestone.sort_order, Milestone.planned_start.nulls_last(), Milestone.created_at)
    )
    items = []
    for m in rows:
        out = MilestoneOut.model_validate(m)
        out.task_count = counts.get(m.id, 0)
        items.append(out)
    total = sum((i.weight_pct for i in items), Decimal("0"))
    return MilestoneList(items=items, weights_total=total, weights_valid=total == 100)


def create_milestone(
    db: Session, user: CurrentUser, project_id: uuid.UUID, data: MilestoneCreate
) -> Milestone:
    get_project(db, user, project_id, write=True)
    _check_weight(db, project_id, data.weight_pct)
    m = Milestone(project_id=project_id, **data.model_dump())
    MilestoneRepository(db, user.org_id).add(m, actor_id=user.id)
    db.commit()
    db.refresh(m)
    return m


def _milestone_for_write(db: Session, user: CurrentUser, milestone_id: uuid.UUID) -> Milestone:
    m = MilestoneRepository(db, user.org_id).get_or_404(milestone_id)
    get_project(db, user, m.project_id, write=True)
    return m


def update_milestone(
    db: Session, user: CurrentUser, milestone_id: uuid.UUID, data: MilestoneUpdate
) -> Milestone:
    m = _milestone_for_write(db, user, milestone_id)
    fields = data.model_dump(exclude_unset=True)
    if "weight_pct" in fields and fields["weight_pct"] is not None:
        _check_weight(db, m.project_id, fields["weight_pct"], exclude=m.id)
    for k, v in fields.items():
        if k == "weight_pct" and v is None:
            continue
        setattr(m, k, v)
    if m.planned_start and m.planned_end and m.planned_end < m.planned_start:
        raise DomainError("Planned end must be on or after planned start", code="INVALID_DATES")
    m.updated_by = user.id
    db.commit()
    db.refresh(m)
    return m


def archive_milestone(db: Session, user: CurrentUser, milestone_id: uuid.UUID) -> None:
    m = _milestone_for_write(db, user, milestone_id)
    repo = MilestoneRepository(db, user.org_id)
    task_repo = TaskRepository(db, user.org_id)
    for t in db.scalars(task_repo.query().where(Task.milestone_id == m.id)):
        task_repo.archive(t, actor_id=user.id)
    repo.archive(m, actor_id=user.id)
    db.commit()


# ---- tasks ------------------------------------------------------------------
def _task_out(t: Task, today: date) -> TaskOut:
    out = TaskOut.model_validate(t)
    out.is_overdue = bool(
        t.planned_end and t.planned_end < today and t.status != TaskStatus.DONE.value
    )
    return out


def list_tasks(
    db: Session,
    user: CurrentUser,
    project_id: uuid.UUID,
    *,
    milestone_id: uuid.UUID | None = None,
    contract_id: uuid.UUID | None = None,
    status: TaskStatus | None = None,
    overdue: bool | None = None,
) -> list[TaskOut]:
    get_project(db, user, project_id)
    stmt = TaskRepository(db, user.org_id).query().where(Task.project_id == project_id)
    if user.role == Role.CONTRACTOR:
        own = select(Contract.id).where(Contract.contractor_id == user.contractor_id)
        stmt = stmt.where(Task.contract_id.in_(own))
    if milestone_id:
        stmt = stmt.where(Task.milestone_id == milestone_id)
    if contract_id:
        stmt = stmt.where(Task.contract_id == contract_id)
    if status:
        stmt = stmt.where(Task.status == status.value)
    today = org_today(db, user.org_id)
    if overdue:
        stmt = stmt.where(Task.planned_end < today, Task.status != TaskStatus.DONE.value)
    stmt = stmt.order_by(Task.sort_order, Task.planned_start.nulls_last(), Task.created_at)
    return [_task_out(t, today) for t in db.scalars(stmt)]


def _validate_task_links(
    db: Session,
    user: CurrentUser,
    project_id: uuid.UUID,
    milestone_id: uuid.UUID | None,
    contract_id: uuid.UUID | None,
) -> None:
    if milestone_id is not None:
        m = MilestoneRepository(db, user.org_id).get(milestone_id)
        if m is None or m.project_id != project_id:
            raise DomainError(
                "Milestone does not belong to this project", code="MILESTONE_PROJECT_MISMATCH"
            )
    if contract_id is not None:
        c = db.scalar(
            select(Contract).where(
                Contract.id == contract_id,
                Contract.organization_id == user.org_id,
                Contract.archived_at.is_(None),
            )
        )
        if c is None or c.project_id != project_id:
            raise DomainError(
                "Contract does not belong to this project", code="CONTRACT_PROJECT_MISMATCH"
            )
        if c.status == ContractStatus.CANCELLED.value:
            raise DomainError("Contract is cancelled", code="CONTRACT_CANCELLED")


def create_task(db: Session, user: CurrentUser, project_id: uuid.UUID, data: TaskCreate) -> TaskOut:
    get_project(db, user, project_id, write=True)
    _validate_task_links(db, user, project_id, data.milestone_id, data.contract_id)
    t = Task(project_id=project_id, **data.model_dump())
    TaskRepository(db, user.org_id).add(t, actor_id=user.id)
    db.commit()
    db.refresh(t)
    return _task_out(t, org_today(db, user.org_id))


def _task_for(db: Session, user: CurrentUser, task_id: uuid.UUID, *, write: bool) -> Task:
    t = TaskRepository(db, user.org_id).get_or_404(task_id)
    get_project(db, user, t.project_id, write=write)
    if user.role == Role.CONTRACTOR:
        c = db.get(Contract, t.contract_id) if t.contract_id else None
        if c is None or c.contractor_id != user.contractor_id:
            raise NotFound("Task not found")
    return t


def get_task(db: Session, user: CurrentUser, task_id: uuid.UUID) -> TaskOut:
    return _task_out(_task_for(db, user, task_id, write=False), org_today(db, user.org_id))


def update_task(db: Session, user: CurrentUser, task_id: uuid.UUID, data: TaskUpdate) -> TaskOut:
    t = _task_for(db, user, task_id, write=True)
    fields = data.model_dump(exclude_unset=True)
    _validate_task_links(
        db,
        user,
        t.project_id,
        fields.get("milestone_id"),
        fields.get("contract_id") if "contract_id" in fields else None,
    )
    for k, v in fields.items():
        if v is None and k in {"milestone_id", "name", "weight", "status", "sort_order"}:
            continue
        setattr(t, k, v)
    if t.planned_start and t.planned_end and t.planned_end < t.planned_start:
        raise DomainError("Planned end must be on or after planned start", code="INVALID_DATES")
    t.updated_by = user.id
    db.commit()
    db.refresh(t)
    return _task_out(t, org_today(db, user.org_id))


def archive_task(db: Session, user: CurrentUser, task_id: uuid.UUID) -> None:
    t = _task_for(db, user, task_id, write=True)
    TaskRepository(db, user.org_id).archive(t, actor_id=user.id)
    db.commit()
