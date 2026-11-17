import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.common.enums import Role, Trade, WorkerStatus
from app.core.db import get_db
from app.core.pagination import Page, PageParams, page_params
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user, require_roles
from app.modules.workforce import service
from app.modules.workforce.schemas import (
    AssignmentCreate,
    AssignmentOut,
    AssignmentUpdate,
    WageRateCreate,
    WageRateOut,
    WorkerCreate,
    WorkerLimitedOut,
    WorkerOut,
    WorkerUpdate,
)

router = APIRouter(tags=["workers"])

employers = require_roles(Role.ORG_ADMIN, Role.SITE_MANAGER, Role.CONTRACTOR)


@router.get("/workers", response_model=Page[WorkerOut] | Page[WorkerLimitedOut])
def list_workers(
    q: str | None = Query(None, max_length=100),
    contractor_id: uuid.UUID | None = Query(None),
    direct_only: bool = Query(False, description="Only direct hires (no contractor)"),
    project_id: uuid.UUID | None = Query(None),
    assigned_on: date | None = Query(None, description="With project_id; default today"),
    trade: Trade | None = Query(None),
    status: WorkerStatus | None = Query(None),
    params: PageParams = Depends(page_params),
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> Page[WorkerOut] | Page[WorkerLimitedOut]:
    items, total = service.list_workers(
        db,
        storage,
        user,
        params,
        q=q,
        contractor_id=contractor_id,
        direct_only=direct_only,
        project_id=project_id,
        assigned_on=assigned_on,
        trade=trade,
        status=status,
    )
    if user.role == Role.VIEWER:
        return Page[WorkerLimitedOut](
            items=items,
            total=total,
            page=params.page,
            page_size=params.page_size,
        )
    return Page[WorkerOut](
        items=items,
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("/workers", response_model=WorkerOut, status_code=201)
def create_worker(
    data: WorkerCreate,
    user: CurrentUser = Depends(employers),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> WorkerOut:
    return service.create_worker(db, storage, user, data)


@router.get("/workers/{worker_id}", response_model=WorkerOut | WorkerLimitedOut)
def get_worker(
    worker_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> WorkerOut | WorkerLimitedOut:
    return service.get_worker(db, storage, user, worker_id)


@router.patch("/workers/{worker_id}", response_model=WorkerOut)
def update_worker(
    worker_id: uuid.UUID,
    data: WorkerUpdate,
    user: CurrentUser = Depends(employers),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> WorkerOut:
    return service.update_worker(db, storage, user, worker_id, data)


@router.delete("/workers/{worker_id}", status_code=204)
def archive_worker(
    worker_id: uuid.UUID, user: CurrentUser = Depends(employers), db: Session = Depends(get_db)
) -> Response:
    service.archive_worker(db, user, worker_id)
    return Response(status_code=204)


@router.post("/workers/{worker_id}/photo", response_model=WorkerOut)
def upload_photo(
    worker_id: uuid.UUID,
    file: UploadFile = File(...),
    user: CurrentUser = Depends(employers),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> WorkerOut:
    return service.set_photo(db, storage, user, worker_id, file)


@router.get("/workers/{worker_id}/wage-rates", response_model=list[WageRateOut])
def list_wage_rates(
    worker_id: uuid.UUID, user: CurrentUser = Depends(employers), db: Session = Depends(get_db)
) -> list[WageRateOut]:
    return [WageRateOut.model_validate(r) for r in service.list_wage_rates(db, user, worker_id)]


@router.post("/workers/{worker_id}/wage-rates", response_model=WageRateOut, status_code=201)
def add_wage_rate(
    worker_id: uuid.UUID,
    data: WageRateCreate,
    user: CurrentUser = Depends(employers),
    db: Session = Depends(get_db),
) -> WageRateOut:
    return WageRateOut.model_validate(service.add_wage_rate(db, user, worker_id, data))


@router.get("/workers/{worker_id}/assignments", response_model=list[AssignmentOut])
def list_assignments(
    worker_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> list[AssignmentOut]:
    return service.list_assignments(db, user, worker_id)


@router.post("/workers/{worker_id}/assignments", response_model=AssignmentOut, status_code=201)
def create_assignment(
    worker_id: uuid.UUID,
    data: AssignmentCreate,
    user: CurrentUser = Depends(employers),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    return service.create_assignment(db, user, worker_id, data)


@router.patch("/assignments/{assignment_id}", response_model=AssignmentOut)
def end_assignment(
    assignment_id: uuid.UUID,
    data: AssignmentUpdate,
    user: CurrentUser = Depends(employers),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    return service.end_assignment(db, user, assignment_id, data.end_date)
