import uuid
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.common.enums import FileKind
from app.core.errors import AppError, NotFound
from app.core.storage import Storage
from app.modules.files.models import StoredFile
from app.modules.files.service import save_upload
from app.modules.orgs.models import Organization
from app.modules.orgs.schemas import OrgOut, OrgSettings, OrgSummary, OrgUpdate


def get_org(db: Session, org_id: uuid.UUID) -> Organization:
    org = db.get(Organization, org_id)
    if org is None:
        raise NotFound("Organization not found")
    return org


def logo_url(db: Session, storage: Storage, org: Organization) -> str | None:
    if org.logo_file_id is None:
        return None
    f = db.get(StoredFile, org.logo_file_id)
    return storage.presigned_get_url(f.storage_key) if f else None


def to_out(db: Session, storage: Storage, org: Organization) -> OrgOut:
    return OrgOut(
        id=org.id,
        name=org.name,
        timezone=org.timezone,
        currency=org.currency,
        logo_file_id=org.logo_file_id,
        logo_url=logo_url(db, storage, org),
        settings=OrgSettings.from_db(org.settings),
    )


def to_summary(db: Session, storage: Storage, org: Organization) -> OrgSummary:
    return OrgSummary(
        id=org.id,
        name=org.name,
        timezone=org.timezone,
        currency=org.currency,
        logo_url=logo_url(db, storage, org),
    )


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def update_org(
    db: Session, org: Organization, data: OrgUpdate, actor_id: uuid.UUID
) -> Organization:
    if data.name is not None:
        org.name = data.name.strip()
    if data.timezone is not None:
        org.timezone = data.timezone
    if data.currency is not None:
        org.currency = data.currency
    if data.settings is not None:
        current = OrgSettings.from_db(org.settings).to_db()
        try:
            org.settings = OrgSettings.model_validate(_deep_merge(current, data.settings)).to_db()
        except ValidationError as exc:
            raise AppError(
                "Invalid settings",
                code="VALIDATION_ERROR",
                status_code=422,
                details={"errors": exc.errors(include_url=False, include_context=False)},
            ) from exc
    org.updated_by = actor_id
    db.commit()
    db.refresh(org)
    return org


def set_logo(
    db: Session, storage: Storage, org: Organization, upload: UploadFile, actor_id: uuid.UUID
) -> Organization:
    f = save_upload(
        db,
        storage,
        organization_id=org.id,
        kind=FileKind.ORG_LOGO,
        upload=upload,
        uploaded_by=actor_id,
        keep_transparency=True,
    )
    org.logo_file_id = f.id
    org.updated_by = actor_id
    db.commit()
    db.refresh(org)
    return org


def org_today(db: Session, org_id: uuid.UUID) -> date:
    """Calendar 'today' in the organization's timezone (dates are org-local, D-028)."""
    org = get_org(db, org_id)
    return datetime.now(ZoneInfo(org.timezone)).date()
