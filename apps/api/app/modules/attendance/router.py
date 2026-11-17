import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.storage import Storage, get_storage
from app.modules.attendance import service
from app.modules.attendance.schemas import RangeRecord, Sheet, SheetSave
from app.modules.auth.deps import CurrentUser, require_org_user

router = APIRouter(tags=["attendance"])


@router.get("/projects/{project_id}/attendance/{day}", response_model=Sheet)
def get_sheet(
    project_id: uuid.UUID,
    day: date,
    contractor_id: uuid.UUID | None = Query(None),
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> Sheet:
    return service.get_sheet(db, storage, user, project_id, day, contractor_id=contractor_id)


@router.put("/projects/{project_id}/attendance/{day}", response_model=Sheet)
def save_sheet(
    project_id: uuid.UUID,
    day: date,
    data: SheetSave,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> Sheet:
    return service.save_sheet(db, storage, user, project_id, day, data.records)


@router.get("/projects/{project_id}/attendance", response_model=list[RangeRecord])
def list_range(
    project_id: uuid.UUID,
    from_: date = Query(alias="from"),
    to: date = Query(),
    worker_id: uuid.UUID | None = Query(None),
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> list[RangeRecord]:
    return service.list_range(db, user, project_id, from_, to, worker_id)
