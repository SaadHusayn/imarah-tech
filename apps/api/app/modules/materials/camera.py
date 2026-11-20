"""Materials camera, web-app side (D-062): what the camera sees next to the ledger, and the
suggested consumptions a site manager confirms (→ normal `consumed` transaction) or dismisses."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.core.pagination import PageParams, paginate
from app.core.storage import Storage
from app.modules.auth.deps import CurrentUser
from app.modules.files.models import StoredFile
from app.modules.files.service import file_urls
from app.modules.integrations_cv.models import CvMaterialObservation, CvMaterialZone
from app.modules.materials.models import Material, MaterialSuggestion, ProjectMaterialStock
from app.modules.materials.schemas import (
    CameraMaterialRow,
    CameraView,
    CameraZoneRow,
    SuggestionConfirm,
    SuggestionOut,
    TxnCreate,
)
from app.modules.materials.service import _managers_only, create_transaction
from app.modules.projects.access import get_project
from app.modules.users.models import User


def _url(db: Session, storage: Storage, file_id: uuid.UUID | None) -> str | None:
    if file_id is None:
        return None
    f = db.get(StoredFile, file_id)
    return file_urls(storage, f)[0] if f else None


def _label_map(db: Session, org_id: uuid.UUID) -> dict[str, Material]:
    out: dict[str, Material] = {}
    for m in db.scalars(
        select(Material)
        .where(
            Material.organization_id == org_id,
            Material.archived_at.is_(None),
            Material.cv_label.is_not(None),
        )
        .order_by(Material.name)
    ):
        out.setdefault(m.cv_label or "", m)
    return out


def camera_view(
    db: Session, storage: Storage, user: CurrentUser, project_id: uuid.UUID
) -> CameraView:
    _managers_only(user)
    get_project(db, user, project_id)
    latest_ids = (
        select(
            func.max(CvMaterialObservation.observed_at).label("at"), CvMaterialObservation.camera_id
        )
        .where(CvMaterialObservation.project_id == project_id)
        .group_by(CvMaterialObservation.camera_id)
        .subquery()
    )
    latest = list(
        db.scalars(
            select(CvMaterialObservation)
            .join(
                latest_ids,
                (CvMaterialObservation.camera_id == latest_ids.c.camera_id)
                & (CvMaterialObservation.observed_at == latest_ids.c.at),
            )
            .where(CvMaterialObservation.project_id == project_id)
        )
    )
    snap = db.scalar(
        select(CvMaterialObservation.snapshot_file_id)
        .where(
            CvMaterialObservation.project_id == project_id,
            CvMaterialObservation.snapshot_file_id.is_not(None),
        )
        .order_by(CvMaterialObservation.observed_at.desc())
        .limit(1)
    )
    counts: dict[str, list[int]] = {}
    for o in latest:
        for c in o.counts:
            row = counts.setdefault(c["label"], [0, 0])
            row[0] += int(c["present"])
            row[1] += int(c["used"])
    labels = _label_map(db, user.org_id)
    balances = dict(
        db.execute(
            select(ProjectMaterialStock.material_id, ProjectMaterialStock.balance).where(
                ProjectMaterialStock.project_id == project_id
            )
        ).all()
    )
    rows = []
    for label, (present, used) in sorted(counts.items()):
        m = labels.get(label)
        rows.append(
            CameraMaterialRow(
                material_id=m.id if m else None,
                material_name=m.name if m else None,
                label=label,
                unit=m.unit if m else None,
                camera_present=present,
                camera_used=used,
                camera_qty=(Decimal(present) * m.cv_units_per_item).quantize(Decimal("0.001"))
                if m
                else None,
                ledger_balance=balances.get(m.id, Decimal(0)) if m else None,
            )
        )
    zones = []
    for z in db.scalars(
        select(CvMaterialZone)
        .where(CvMaterialZone.project_id == project_id)
        .order_by(CvMaterialZone.camera_id, CvMaterialZone.zone_key)
    ):
        m = db.get(Material, z.material_id) if z.material_id else None
        zones.append(
            CameraZoneRow(
                camera_id=z.camera_id,
                zone_key=z.zone_key,
                name=z.name,
                material_name=m.name if m else None,
                status=z.status,
                sees=z.sees,
                status_at=z.status_at,
            )
        )
    cams = sorted({o.camera_id for o in latest} | {z.camera_id for z in zones})
    pending = db.scalar(
        select(func.count())
        .select_from(MaterialSuggestion)
        .where(MaterialSuggestion.project_id == project_id, MaterialSuggestion.status == "pending")
    )
    return CameraView(
        cameras=cams,
        observed_at=max((o.observed_at for o in latest), default=None),
        snapshot_url=_url(db, storage, snap),
        rows=rows,
        zones=zones,
        pending_suggestions=int(pending or 0),
    )


def _out(db: Session, storage: Storage, s: MaterialSuggestion) -> SuggestionOut:
    m = db.get(Material, s.material_id)
    assert m is not None
    zone = (
        db.scalar(
            select(CvMaterialZone.name).where(
                CvMaterialZone.project_id == s.project_id,
                CvMaterialZone.camera_id == s.camera_id,
                CvMaterialZone.zone_key == s.zone_key,
            )
        )
        if s.zone_key
        else None
    )
    obs = db.get(CvMaterialObservation, s.observation_id)
    who = db.get(User, s.decided_by) if s.decided_by else None
    return SuggestionOut(
        id=s.id,
        material_id=m.id,
        material_name=m.name,
        unit=m.unit,
        camera_id=s.camera_id,
        kind=s.kind,
        label=s.label,
        zone_key=s.zone_key,
        zone_name=zone,
        items_count=s.items_count,
        suggested_qty=s.suggested_qty,
        observed_at=s.observed_at,
        status=s.status,
        decided_by_name=who.full_name if who else None,
        decided_at=s.decided_at,
        transaction_id=s.transaction_id,
        snapshot_url=_url(db, storage, obs.snapshot_file_id if obs else None),
    )


def list_suggestions(
    db: Session,
    storage: Storage,
    user: CurrentUser,
    project_id: uuid.UUID,
    params: PageParams,
    status: str | None,
) -> tuple[list[SuggestionOut], int]:
    _managers_only(user)
    get_project(db, user, project_id)
    stmt = select(MaterialSuggestion).where(
        MaterialSuggestion.project_id == project_id,
        MaterialSuggestion.organization_id == user.org_id,
    )
    if status:
        stmt = stmt.where(MaterialSuggestion.status == status)
    rows, total = paginate(
        db, stmt.order_by(MaterialSuggestion.observed_at.desc(), MaterialSuggestion.id), params
    )
    return [_out(db, storage, s) for s in rows], total


def _pending(
    db: Session, user: CurrentUser, project_id: uuid.UUID, suggestion_id: uuid.UUID
) -> MaterialSuggestion:
    _managers_only(user)
    get_project(db, user, project_id, write=True)
    s = db.scalar(
        select(MaterialSuggestion)
        .where(
            MaterialSuggestion.id == suggestion_id,
            MaterialSuggestion.project_id == project_id,
            MaterialSuggestion.organization_id == user.org_id,
        )
        .with_for_update()
    )
    if s is None:
        raise NotFound("Suggestion not found", code="SUGGESTION_NOT_FOUND")
    if s.status != "pending":
        raise Conflict(f"Suggestion already {s.status}", code="SUGGESTION_DECIDED")
    return s


def confirm(
    db: Session,
    storage: Storage,
    user: CurrentUser,
    project_id: uuid.UUID,
    suggestion_id: uuid.UUID,
    data: SuggestionConfirm,
) -> SuggestionOut:
    s = _pending(db, user, project_id, suggestion_id)
    note = (data.note or "").strip() or f"From materials camera {s.camera_id}"
    txn = create_transaction(
        db,
        user,
        project_id,
        TxnCreate(
            type="consumed",
            material_id=s.material_id,
            quantity=data.quantity,
            txn_date=data.txn_date,
            task_id=data.task_id,
            note=note,
        ),
        commit=False,
    )[0]
    s.status, s.decided_by, s.decided_at = "confirmed", user.id, datetime.now(UTC)
    s.transaction_id = txn.id
    db.commit()
    return _out(db, storage, s)


def dismiss(
    db: Session,
    storage: Storage,
    user: CurrentUser,
    project_id: uuid.UUID,
    suggestion_id: uuid.UUID,
) -> SuggestionOut:
    s = _pending(db, user, project_id, suggestion_id)
    s.status, s.decided_by, s.decided_at = "dismissed", user.id, datetime.now(UTC)
    db.commit()
    return _out(db, storage, s)
