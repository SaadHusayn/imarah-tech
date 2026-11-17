import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.common.enums import ProjectStatus, Role, TaskStatus
from app.core.db import get_db
from app.core.pagination import Page, PageParams, page_params
from app.modules.auth.deps import CurrentUser, require_org_user, require_roles
from app.modules.projects import service
from app.modules.projects.access import get_project
from app.modules.projects.schemas import (
    MemberOut,
    MembersUpdate,
    MilestoneCreate,
    MilestoneList,
    MilestoneOut,
    MilestoneUpdate,
    PpeRequirements,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)

router = APIRouter(tags=["projects"])

admin_only = require_roles(Role.ORG_ADMIN)
managers = require_roles(Role.ORG_ADMIN, Role.SITE_MANAGER)


# ---- projects ---------------------------------------------------------------
@router.get("/projects", response_model=Page[ProjectOut])
def list_projects(
    status: ProjectStatus | None = Query(None),
    q: str | None = Query(None, max_length=100),
    params: PageParams = Depends(page_params),
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> Page[ProjectOut]:
    rows, total = service.list_projects(db, user, params, status=status, q=q)
    return Page[ProjectOut](
        items=[ProjectOut.model_validate(r) for r in rows],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("/projects", response_model=ProjectOut, status_code=201)
def create_project(
    data: ProjectCreate, user: CurrentUser = Depends(admin_only), db: Session = Depends(get_db)
) -> ProjectOut:
    return ProjectOut.model_validate(service.create_project(db, user, data))


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_project_detail(
    project_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> ProjectOut:
    return ProjectOut.model_validate(get_project(db, user, project_id))


@router.patch("/projects/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: uuid.UUID,
    data: ProjectUpdate,
    user: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> ProjectOut:
    return ProjectOut.model_validate(service.update_project(db, user, project_id, data))


@router.delete("/projects/{project_id}", status_code=204)
def archive_project(
    project_id: uuid.UUID, user: CurrentUser = Depends(admin_only), db: Session = Depends(get_db)
) -> Response:
    service.archive_project(db, user, project_id)
    return Response(status_code=204)


# ---- members ----------------------------------------------------------------
@router.get("/projects/{project_id}/members", response_model=list[MemberOut])
def list_members(
    project_id: uuid.UUID, user: CurrentUser = Depends(managers), db: Session = Depends(get_db)
) -> list[MemberOut]:
    return service.list_members(db, user, project_id)


@router.put("/projects/{project_id}/members", response_model=list[MemberOut])
def set_members(
    project_id: uuid.UUID,
    data: MembersUpdate,
    user: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> list[MemberOut]:
    return service.set_members(db, user, project_id, data.user_ids)


# ---- PPE --------------------------------------------------------------------
@router.get("/projects/{project_id}/ppe-requirements", response_model=PpeRequirements)
def get_ppe(
    project_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> PpeRequirements:
    return PpeRequirements.model_validate({"items": service.get_ppe(db, user, project_id)})


@router.put("/projects/{project_id}/ppe-requirements", response_model=PpeRequirements)
def set_ppe(
    project_id: uuid.UUID,
    data: PpeRequirements,
    user: CurrentUser = Depends(managers),
    db: Session = Depends(get_db),
) -> PpeRequirements:
    items = service.set_ppe(db, user, project_id, [i.value for i in data.items])
    return PpeRequirements.model_validate({"items": items})


# ---- milestones -------------------------------------------------------------
@router.get("/projects/{project_id}/milestones", response_model=MilestoneList)
def list_milestones(
    project_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> MilestoneList:
    return service.list_milestones(db, user, project_id)


@router.post("/projects/{project_id}/milestones", response_model=MilestoneOut, status_code=201)
def create_milestone(
    project_id: uuid.UUID,
    data: MilestoneCreate,
    user: CurrentUser = Depends(managers),
    db: Session = Depends(get_db),
) -> MilestoneOut:
    return MilestoneOut.model_validate(service.create_milestone(db, user, project_id, data))


@router.patch("/milestones/{milestone_id}", response_model=MilestoneOut)
def update_milestone(
    milestone_id: uuid.UUID,
    data: MilestoneUpdate,
    user: CurrentUser = Depends(managers),
    db: Session = Depends(get_db),
) -> MilestoneOut:
    return MilestoneOut.model_validate(service.update_milestone(db, user, milestone_id, data))


@router.delete("/milestones/{milestone_id}", status_code=204)
def archive_milestone(
    milestone_id: uuid.UUID, user: CurrentUser = Depends(managers), db: Session = Depends(get_db)
) -> Response:
    service.archive_milestone(db, user, milestone_id)
    return Response(status_code=204)


# ---- tasks ------------------------------------------------------------------
@router.get("/projects/{project_id}/tasks", response_model=list[TaskOut])
def list_tasks(
    project_id: uuid.UUID,
    milestone_id: uuid.UUID | None = Query(None),
    contract_id: uuid.UUID | None = Query(None),
    status: TaskStatus | None = Query(None),
    overdue: bool | None = Query(None),
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> list[TaskOut]:
    return service.list_tasks(
        db,
        user,
        project_id,
        milestone_id=milestone_id,
        contract_id=contract_id,
        status=status,
        overdue=overdue,
    )


@router.post("/projects/{project_id}/tasks", response_model=TaskOut, status_code=201)
def create_task(
    project_id: uuid.UUID,
    data: TaskCreate,
    user: CurrentUser = Depends(managers),
    db: Session = Depends(get_db),
) -> TaskOut:
    return service.create_task(db, user, project_id, data)


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(
    task_id: uuid.UUID, user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> TaskOut:
    return service.get_task(db, user, task_id)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(
    task_id: uuid.UUID,
    data: TaskUpdate,
    user: CurrentUser = Depends(managers),
    db: Session = Depends(get_db),
) -> TaskOut:
    return service.update_task(db, user, task_id, data)


@router.delete("/tasks/{task_id}", status_code=204)
def archive_task(
    task_id: uuid.UUID, user: CurrentUser = Depends(managers), db: Session = Depends(get_db)
) -> Response:
    service.archive_task(db, user, task_id)
    return Response(status_code=204)
