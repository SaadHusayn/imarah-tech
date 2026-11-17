import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user
from app.modules.orgs.service import org_today
from app.modules.progress import service
from app.modules.progress.schemas import (
    DprListItem,
    DprOut,
    DprSave,
    ProgressCreate,
    ProgressCreated,
    ProgressOut,
    ProjectProgress,
    ReopenIn,
)

router = APIRouter(tags=["progress"])
User = Depends(require_org_user)
Db = Depends(get_db)


@router.get("/tasks/{task_id}/progress-updates", response_model=list[ProgressOut])
def task_history(
    task_id: uuid.UUID, user: CurrentUser = User, db: Session = Db
) -> list[ProgressOut]:
    return service.list_task_progress(db, user, task_id)


@router.post("/tasks/{task_id}/progress-updates", response_model=ProgressCreated, status_code=201)
def add_progress(
    task_id: uuid.UUID, data: ProgressCreate, user: CurrentUser = User, db: Session = Db
) -> ProgressCreated:
    return service.add_progress(db, user, task_id, data)


@router.post("/progress-updates/{update_id}/photos", response_model=ProgressOut)
def add_progress_photo(
    update_id: uuid.UUID,
    file: UploadFile = File(...),
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Depends(get_storage),
) -> ProgressOut:
    return service.add_progress_photo(db, storage, user, update_id, file)


@router.get("/projects/{project_id}/progress", response_model=ProjectProgress)
def project_progress(
    project_id: uuid.UUID, user: CurrentUser = User, db: Session = Db
) -> ProjectProgress:
    return service.project_progress(db, user, project_id)


@router.get("/projects/{project_id}/daily-reports", response_model=list[DprListItem])
def list_dprs(
    project_id: uuid.UUID,
    from_: date | None = Query(None, alias="from"),
    to: date | None = Query(None),
    user: CurrentUser = User,
    db: Session = Db,
) -> list[DprListItem]:
    end = to or org_today(db, user.org_id)
    start = from_ or end - timedelta(days=30)
    return service.list_dprs(db, user, project_id, start, end)


@router.get("/projects/{project_id}/daily-reports/{day}", response_model=DprOut)
def get_dpr(project_id: uuid.UUID, day: date, user: CurrentUser = User, db: Session = Db) -> DprOut:
    return service.get_dpr(db, user, project_id, day)


@router.put("/projects/{project_id}/daily-reports/{day}", response_model=DprOut)
def save_dpr(
    project_id: uuid.UUID, day: date, data: DprSave, user: CurrentUser = User, db: Session = Db
) -> DprOut:
    return service.save_dpr(db, user, project_id, day, data)


@router.post("/daily-reports/{dpr_id}/submit", response_model=DprOut)
def submit_dpr(dpr_id: uuid.UUID, user: CurrentUser = User, db: Session = Db) -> DprOut:
    return service.submit_dpr(db, user, dpr_id)


@router.post("/daily-reports/{dpr_id}/reopen", response_model=DprOut)
def reopen_dpr(
    dpr_id: uuid.UUID, data: ReopenIn, user: CurrentUser = User, db: Session = Db
) -> DprOut:
    return service.reopen_dpr(db, user, dpr_id, data.reason)


@router.post("/daily-reports/{dpr_id}/photos", response_model=DprOut)
def add_dpr_photo(
    dpr_id: uuid.UUID,
    file: UploadFile = File(...),
    caption: str | None = Form(None, max_length=200),
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Depends(get_storage),
) -> DprOut:
    return service.add_dpr_photo(db, storage, user, dpr_id, file, caption)
