import uuid

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.common.enums import InsuranceScope, PolicyStatus
from app.core.db import get_db
from app.core.pagination import Page, PageParams, page_params
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user
from app.modules.insurance import service
from app.modules.insurance.schemas import (
    CoveredWorkersUpdate,
    PolicyCreate,
    PolicyOut,
    PolicyUpdate,
    WorkerBrief,
)

router = APIRouter(tags=["insurance"])
User = Depends(require_org_user)
Db = Depends(get_db)


@router.get("/insurance-policies", response_model=Page[PolicyOut])
def list_policies(
    scope: InsuranceScope | None = Query(None),
    project_id: uuid.UUID | None = Query(None),
    worker_id: uuid.UUID | None = Query(None),
    status: PolicyStatus | None = Query(None),
    params: PageParams = Depends(page_params),
    user: CurrentUser = User,
    db: Session = Db,
) -> Page[PolicyOut]:
    items, total = service.list_policies(
        db, user, params, scope=scope, project_id=project_id, worker_id=worker_id, status=status
    )
    return Page[PolicyOut](items=items, total=total, page=params.page, page_size=params.page_size)


@router.post("/insurance-policies", response_model=PolicyOut, status_code=201)
def create_policy(data: PolicyCreate, user: CurrentUser = User, db: Session = Db) -> PolicyOut:
    return service.create_policy(db, user, data)


@router.get("/insurance-policies/{policy_id}", response_model=PolicyOut)
def get_policy(policy_id: uuid.UUID, user: CurrentUser = User, db: Session = Db) -> PolicyOut:
    return service.get_policy(db, user, policy_id)


@router.patch("/insurance-policies/{policy_id}", response_model=PolicyOut)
def update_policy(
    policy_id: uuid.UUID, data: PolicyUpdate, user: CurrentUser = User, db: Session = Db
) -> PolicyOut:
    return service.update_policy(db, user, policy_id, data)


@router.delete("/insurance-policies/{policy_id}", status_code=204)
def archive_policy(policy_id: uuid.UUID, user: CurrentUser = User, db: Session = Db) -> Response:
    service.archive_policy(db, user, policy_id)
    return Response(status_code=204)


@router.post("/insurance-policies/{policy_id}/document", response_model=PolicyOut)
def upload_document(
    policy_id: uuid.UUID,
    file: UploadFile = File(...),
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Depends(get_storage),
) -> PolicyOut:
    return service.set_document(db, storage, user, policy_id, file)


@router.get("/insurance-policies/{policy_id}/workers", response_model=list[WorkerBrief])
def covered_workers(
    policy_id: uuid.UUID, user: CurrentUser = User, db: Session = Db
) -> list[WorkerBrief]:
    return service.covered_workers(db, user, policy_id)


@router.put("/insurance-policies/{policy_id}/workers", response_model=list[WorkerBrief])
def set_covered_workers(
    policy_id: uuid.UUID, data: CoveredWorkersUpdate, user: CurrentUser = User, db: Session = Db
) -> list[WorkerBrief]:
    return service.set_covered_workers(db, user, policy_id, data.worker_ids)


@router.get("/projects/{project_id}/uninsured-workers", response_model=list[WorkerBrief])
def uninsured(
    project_id: uuid.UUID, user: CurrentUser = User, db: Session = Db
) -> list[WorkerBrief]:
    return service.uninsured_workers(db, user, project_id)
