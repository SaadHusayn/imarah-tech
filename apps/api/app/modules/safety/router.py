import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.common.enums import IncidentStatus, ViolationStatus
from app.core.db import get_db
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user
from app.modules.orgs.service import org_today
from app.modules.safety import service
from app.modules.safety.schemas import (
    IncidentCreate,
    IncidentOut,
    IncidentUpdate,
    SafetySummary,
    ViolationCreate,
    ViolationOut,
    ViolationUpdate,
)

router = APIRouter(tags=["safety"])
User = Depends(require_org_user)
Db = Depends(get_db)
Store = Depends(get_storage)


@router.get("/projects/{project_id}/violations", response_model=list[ViolationOut])
def list_violations(
    project_id: uuid.UUID,
    status: ViolationStatus | None = Query(None),
    worker_id: uuid.UUID | None = Query(None),
    anonymous: bool | None = Query(None),
    source: str | None = Query(None, pattern="^(manual|cv)$"),
    from_: date | None = Query(None, alias="from"),
    to: date | None = Query(None),
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> list[ViolationOut]:
    return service.list_violations(
        db, storage, user, project_id, status=status, worker_id=worker_id, anonymous=anonymous,
        source=source, start=from_, end=to,
    )  # fmt: skip


@router.post("/projects/{project_id}/violations", response_model=ViolationOut, status_code=201)
def create_violation(
    project_id: uuid.UUID,
    data: ViolationCreate,
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> ViolationOut:
    return service.create_violation(db, storage, user, project_id, data)


@router.get("/violations/{violation_id}", response_model=ViolationOut)
def get_violation(
    violation_id: uuid.UUID, user: CurrentUser = User, db: Session = Db, storage: Storage = Store
) -> ViolationOut:
    return service.get_violation(db, storage, user, violation_id)


@router.patch("/violations/{violation_id}", response_model=ViolationOut)
def update_violation(
    violation_id: uuid.UUID,
    data: ViolationUpdate,
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> ViolationOut:
    return service.update_violation(db, storage, user, violation_id, data)


@router.post("/violations/{violation_id}/snapshot", response_model=ViolationOut)
def violation_snapshot(
    violation_id: uuid.UUID,
    file: UploadFile = File(...),
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> ViolationOut:
    return service.set_violation_snapshot(db, storage, user, violation_id, file)


@router.get("/workers/{worker_id}/violations", response_model=list[ViolationOut])
def worker_violations(
    worker_id: uuid.UUID, user: CurrentUser = User, db: Session = Db, storage: Storage = Store
) -> list[ViolationOut]:
    return service.worker_violations(db, storage, user, worker_id)


@router.get("/projects/{project_id}/incidents", response_model=list[IncidentOut])
def list_incidents(
    project_id: uuid.UUID,
    status: IncidentStatus | None = Query(None),
    user: CurrentUser = User,
    db: Session = Db,
) -> list[IncidentOut]:
    return service.list_incidents(db, user, project_id, status)


@router.post("/projects/{project_id}/incidents", response_model=IncidentOut, status_code=201)
def create_incident(
    project_id: uuid.UUID, data: IncidentCreate, user: CurrentUser = User, db: Session = Db
) -> IncidentOut:
    return service.create_incident(db, user, project_id, data)


@router.get("/incidents/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: uuid.UUID, user: CurrentUser = User, db: Session = Db) -> IncidentOut:
    return service.get_incident(db, user, incident_id)


@router.patch("/incidents/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: uuid.UUID, data: IncidentUpdate, user: CurrentUser = User, db: Session = Db
) -> IncidentOut:
    return service.update_incident(db, user, incident_id, data)


@router.post("/incidents/{incident_id}/photos", response_model=IncidentOut)
def incident_photo(
    incident_id: uuid.UUID,
    file: UploadFile = File(...),
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> IncidentOut:
    return service.add_incident_photo(db, storage, user, incident_id, file)


@router.get("/projects/{project_id}/safety-summary", response_model=SafetySummary)
def safety_summary(
    project_id: uuid.UUID,
    from_: date | None = Query(None, alias="from"),
    to: date | None = Query(None),
    user: CurrentUser = User,
    db: Session = Db,
) -> SafetySummary:
    end = to or org_today(db, user.org_id)
    start = from_ or end - timedelta(days=29)
    return service.summary(db, user, project_id, start, end)
