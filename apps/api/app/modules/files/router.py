import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user
from app.modules.files.service import FileRepository, file_urls

router = APIRouter(prefix="/files", tags=["files"])


class FileUrlOut(BaseModel):
    id: uuid.UUID
    url: str
    thumbnail_url: str | None
    mime_type: str
    expires_at: datetime


@router.get("/{file_id}/url", response_model=FileUrlOut)
def get_file_url(
    file_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> FileUrlOut:
    # Phase 0: tenant-scoped only. Later phases tighten this to the owning entity's scope
    # (e.g. a contractor may only open their own workers' photos).
    f = FileRepository(db, user.org_id).get_or_404(file_id)
    url, thumb = file_urls(storage, f)
    ttl = get_settings().presigned_url_ttl_seconds
    return FileUrlOut(
        id=f.id,
        url=url,
        thumbnail_url=thumb,
        mime_type=f.mime_type,
        expires_at=datetime.now(UTC) + timedelta(seconds=ttl),
    )
