"""NFR-05: CV snapshots are deleted after the org's retention; the violation stays."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.storage import MemoryStorage
from app.modules.files.models import StoredFile
from app.modules.files.retention import purge_expired_snapshots
from app.modules.safety.models import SafetyViolation
from tests.helpers import API, create_project, signup


def _file(db: Session, org_id: uuid.UUID, storage: MemoryStorage, age_days: int) -> StoredFile:
    key = f"org/{org_id}/cv_snapshot/{uuid.uuid4()}.jpg"
    storage.put(key, b"jpg", "image/jpeg")
    storage.put(key + ".thumb", b"t", "image/jpeg")
    f = StoredFile(
        organization_id=org_id,
        storage_key=key,
        thumbnail_key=key + ".thumb",
        kind="cv_snapshot",
        mime_type="image/jpeg",
        size_bytes=3,
        created_at=datetime.now(UTC) - timedelta(days=age_days),
    )
    db.add(f)
    db.flush()
    return f


def test_old_snapshots_are_purged(client: TestClient, db: Session, storage: MemoryStorage) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    v = client.post(
        f"{API}/projects/{p['id']}/violations",
        headers=oa.headers,
        json={"violation_types": ["no_helmet"], "detected_at": "2026-08-01T10:00:00+05:00"},
    ).json()
    old = _file(db, oa.org_id, storage, 120)
    fresh = _file(db, oa.org_id, storage, 10)
    row = db.get(SafetyViolation, uuid.UUID(v["id"]))
    assert row is not None
    row.snapshot_file_id = old.id
    db.flush()

    assert purge_expired_snapshots(db, storage) == 1
    assert purge_expired_snapshots(db, storage) == 0  # idempotent
    db.expire_all()
    assert db.get(StoredFile, fresh.id) is not None and db.get(StoredFile, old.id) is None
    assert db.get(SafetyViolation, row.id).snapshot_file_id is None  # type: ignore[union-attr]
    assert set(storage.objects) == {fresh.storage_key, fresh.storage_key + ".thumb"}
    # the violation itself is still listed
    assert client.get(f"{API}/violations/{v['id']}", headers=oa.headers).status_code == 200
