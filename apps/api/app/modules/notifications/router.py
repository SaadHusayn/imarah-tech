import hmac
import uuid

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import Unauthorized
from app.core.pagination import Page, PageParams, page_params
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user
from app.modules.files.retention import purge_expired_snapshots
from app.modules.notifications import scans, service
from app.modules.notifications.schemas import NotificationOut, ScanResult, UnreadCount

router = APIRouter(tags=["notifications"])
jobs_router = APIRouter(prefix="/internal/jobs", tags=["internal"], include_in_schema=False)


@router.get("/notifications", response_model=Page[NotificationOut])
def list_notifications(
    unread: bool = Query(False),
    params: PageParams = Depends(page_params),
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> Page[NotificationOut]:
    rows, total = service.list_notifications(db, user, params, unread=unread)
    return Page[NotificationOut](
        items=[NotificationOut.model_validate(r) for r in rows],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/notifications/unread-count", response_model=UnreadCount)
def unread_count(
    user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> UnreadCount:
    return UnreadCount(unread=service.unread_count(db, user))


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> NotificationOut:
    return NotificationOut.model_validate(service.mark_read(db, user, notification_id))


@router.post("/notifications/read-all", response_model=UnreadCount)
def mark_all_read(
    user: CurrentUser = Depends(require_org_user), db: Session = Depends(get_db)
) -> UnreadCount:
    service.mark_all_read(db, user)
    return UnreadCount(unread=0)


def _job_token(x_job_token: str | None = Header(None)) -> None:
    secret = get_settings().internal_jobs_secret
    if not x_job_token or not secret or not hmac.compare_digest(x_job_token, secret):
        raise Unauthorized("Invalid job token")


@jobs_router.post("/notifications-scan/run", response_model=ScanResult)
def run_scan(_: None = Depends(_job_token), db: Session = Depends(get_db)) -> ScanResult:
    return scans.run_all(db)


@jobs_router.post("/snapshot-retention/run")
def run_retention(
    _: None = Depends(_job_token),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> dict[str, int]:
    return {"purged": purge_expired_snapshots(db, storage)}
