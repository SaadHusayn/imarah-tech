from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.core.db import get_db
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user, require_roles
from app.modules.orgs import service
from app.modules.orgs.schemas import OrgOut, OrgUpdate

router = APIRouter(prefix="/org", tags=["organization"])


@router.get("", response_model=OrgOut)
def get_org(
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> OrgOut:
    return service.to_out(db, storage, service.get_org(db, user.org_id))


@router.patch("", response_model=OrgOut)
def update_org(
    data: OrgUpdate,
    user: CurrentUser = Depends(require_roles(Role.ORG_ADMIN)),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> OrgOut:
    org = service.update_org(db, service.get_org(db, user.org_id), data, user.id)
    return service.to_out(db, storage, org)


@router.post("/logo", response_model=OrgOut)
def upload_logo(
    file: UploadFile = File(...),
    user: CurrentUser = Depends(require_roles(Role.ORG_ADMIN)),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> OrgOut:
    org = service.set_logo(db, storage, service.get_org(db, user.org_id), file, user.id)
    return service.to_out(db, storage, org)
