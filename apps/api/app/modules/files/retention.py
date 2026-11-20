"""Snapshot retention (NFR-05): CV snapshots and face crops are deleted after the org's
``snapshot_retention_days`` (default 90). The violation itself stays; its image links are
cleared by the ``ON DELETE SET NULL`` foreign keys."""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.enums import FileKind
from app.core.storage import Storage
from app.modules.files.models import StoredFile
from app.modules.orgs.models import Organization
from app.modules.orgs.schemas import OrgSettings

log = logging.getLogger("imarah.retention")
BATCH = 500
KINDS = (FileKind.CV_SNAPSHOT.value, FileKind.CV_FACE_CROP.value)


def purge_expired_snapshots(db: Session, storage: Storage, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    removed = 0
    for org in db.scalars(select(Organization)):
        days = OrgSettings.from_db(org.settings).snapshot_retention_days
        files = list(
            db.scalars(
                select(StoredFile)
                .where(
                    StoredFile.organization_id == org.id,
                    StoredFile.kind.in_(KINDS),
                    StoredFile.created_at < now - timedelta(days=days),
                )
                .limit(BATCH)
            )
        )
        for f in files:
            for key in (f.storage_key, f.thumbnail_key):
                if key:
                    try:
                        storage.delete(key)
                    except Exception:  # object already gone: still drop the row
                        log.warning("could not delete object for file %s", f.id)
            db.delete(f)
            removed += 1
        db.commit()
    return removed
