"""Materials camera, device side (contract v1.2, D-062/D-063): zones drawn on the station page and
observations from Hadi's materials model. Items or zones that went *used* become suggested
consumptions; the ledger is only changed when a site manager confirms one."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import UploadFile
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.common.enums import FileKind
from app.core.errors import AppError, DomainError, NotFound
from app.core.storage import Storage
from app.modules.files.service import save_upload
from app.modules.integrations_cv.models import (
    CvDevice,
    CvMaterialObservation,
    CvMaterialZone,
)
from app.modules.integrations_cv.schemas import (
    MaterialObservation,
    MaterialObservationOut,
    MaterialZone,
    MaterialZoneOut,
    MaterialZonesPut,
)
from app.modules.integrations_cv.service import (
    MAX_CLOCK_SKEW,
    MAX_EVENT_AGE,
    _require_project,
    _upload_bytes,
)
from app.modules.materials.models import Material, MaterialSuggestion, ProjectMaterialStock
from app.modules.notifications.service import notify_material_suggestion


def _zone_out(db: Session, z: CvMaterialZone) -> MaterialZoneOut:
    m = db.get(Material, z.material_id) if z.material_id else None
    return MaterialZoneOut(
        zone_key=z.zone_key,
        name=z.name,
        box=list(z.box),
        material_id=z.material_id,
        material_name=m.name if m else None,
        status=z.status,
        sees=z.sees,
        status_at=z.status_at,
    )


def _zones(db: Session, project_id: uuid.UUID, camera_id: str) -> list[CvMaterialZone]:
    return list(
        db.scalars(
            select(CvMaterialZone)
            .where(CvMaterialZone.project_id == project_id, CvMaterialZone.camera_id == camera_id)
            .order_by(CvMaterialZone.zone_key)
        )
    )


def get_zones(
    db: Session, device: CvDevice, project_id: uuid.UUID, camera_id: str
) -> list[MaterialZoneOut]:
    _require_project(db, device, project_id)
    return [_zone_out(db, z) for z in _zones(db, project_id, camera_id)]


def put_zones(
    db: Session, device: CvDevice, project_id: uuid.UUID, camera_id: str, data: MaterialZonesPut
) -> list[MaterialZoneOut]:
    """Replace the camera's zones. A zone keeping its key keeps its last state."""
    _require_project(db, device, project_id)
    keys = [z.zone_key for z in data.zones]
    if len(set(keys)) != len(keys):
        raise DomainError("Zone keys must be unique", code="DUPLICATE_ZONE")
    mids = {z.material_id for z in data.zones if z.material_id}
    if mids:
        found = set(
            db.scalars(
                select(Material.id).where(
                    Material.id.in_(mids),
                    Material.organization_id == device.organization_id,
                    Material.archived_at.is_(None),
                )
            )
        )
        if found != mids:
            raise NotFound("Material not found", code="MATERIAL_NOT_FOUND")
    existing = {z.zone_key: z for z in _zones(db, project_id, camera_id)}
    db.execute(
        delete(CvMaterialZone).where(
            CvMaterialZone.project_id == project_id,
            CvMaterialZone.camera_id == camera_id,
            CvMaterialZone.zone_key.not_in(keys),
        )
    )
    for z in data.zones:
        row = existing.get(z.zone_key)
        if row is None:
            row = CvMaterialZone(
                organization_id=device.organization_id,
                project_id=project_id,
                camera_id=camera_id,
                zone_key=z.zone_key,
            )
            db.add(row)
        elif row.material_id != z.material_id:
            row.status = row.sees = row.status_at = None  # different material: old state is moot
        row.name = z.name.strip()
        row.box = [round(v, 4) for v in z.box]
        row.material_id = z.material_id
    db.commit()
    return [_zone_out(db, z) for z in _zones(db, project_id, camera_id)]


def resolve_material(
    db: Session, org_id: uuid.UUID, project_id: uuid.UUID, label: str, zone: MaterialZone | None
) -> Material | None:
    """Zone's material wins; else the catalogue material whose camera label matches (D-063).
    Several with the same label: the one with stock on this project, then by name."""
    if zone is not None and zone.material_id:
        m = db.get(Material, zone.material_id)
        if m is not None and m.archived_at is None:
            return m
    label = " ".join(label.lower().split())
    rows = list(
        db.execute(
            select(Material, ProjectMaterialStock.balance)
            .outerjoin(
                ProjectMaterialStock,
                (ProjectMaterialStock.material_id == Material.id)
                & (ProjectMaterialStock.project_id == project_id),
            )
            .where(
                Material.organization_id == org_id,
                Material.archived_at.is_(None),
                Material.cv_label == label,
            )
            .order_by(Material.name)
        )
    )
    if not rows:
        return None
    rows.sort(key=lambda r: (not (r[1] or 0) > 0, r[0].name))
    return rows[0][0]


def observation(
    db: Session,
    storage: Storage,
    device: CvDevice,
    raw_event: str,
    snapshot: UploadFile | None,
) -> tuple[MaterialObservationOut, bool]:
    try:
        ev = MaterialObservation.model_validate_json(raw_event)
    except ValidationError as exc:
        raise AppError(
            "Invalid event",
            code="VALIDATION_ERROR",
            status_code=422,
            details={"errors": exc.errors(include_url=False, include_context=False)},
        ) from exc
    if db.scalar(
        select(CvMaterialObservation.id).where(CvMaterialObservation.event_id == ev.event_id)
    ):
        return MaterialObservationOut(event_id=ev.event_id, status="duplicate"), False
    _require_project(db, device, ev.project_id)
    now = datetime.now(UTC)
    if ev.observed_at > now + MAX_CLOCK_SKEW or ev.observed_at < now - MAX_EVENT_AGE:
        raise DomainError("observed_at is outside the accepted window", code="INVALID_TIMESTAMP")
    snap = (
        save_upload(
            db,
            storage,
            organization_id=device.organization_id,
            kind=FileKind.CV_SNAPSHOT,
            upload=_upload_bytes(snapshot),
            uploaded_by=None,
        )
        if snapshot is not None
        else None
    )
    obs = CvMaterialObservation(
        event_id=ev.event_id,
        organization_id=device.organization_id,
        project_id=ev.project_id,
        device_id=device.id,
        camera_id=ev.camera_id,
        observed_at=ev.observed_at,
        mode=ev.mode,
        counts=[c.model_dump() for c in ev.counts],
        zones=[z.model_dump() for z in ev.zones],
        used=[u.model_dump() for u in ev.used],
        snapshot_file_id=snap.id if snap else None,
    )
    db.add(obs)
    db.flush()

    zones = {z.zone_key: z for z in _zones(db, ev.project_id, ev.camera_id)}
    for oz in ev.zones:
        row = zones.get(oz.zone_key)
        if row is not None and (row.status_at is None or row.status_at <= ev.observed_at):
            row.status, row.sees, row.status_at = oz.status, oz.sees, ev.observed_at

    created = 0
    for u in ev.used:
        zrow = zones.get(u.zone_key) if u.zone_key else None
        zone = _zone_out(db, zrow) if zrow else None
        material = resolve_material(db, device.organization_id, ev.project_id, u.label, zone)
        if material is None:
            continue  # label not linked to any catalogue material: kept on the observation only
        count = u.count or len(u.item_ids) or None
        qty = (
            (Decimal(count) * material.cv_units_per_item).quantize(Decimal("0.001"))
            if u.kind == "items" and count
            else None
        )
        sug = MaterialSuggestion(
            organization_id=device.organization_id,
            project_id=ev.project_id,
            material_id=material.id,
            observation_id=obs.id,
            camera_id=ev.camera_id,
            kind=u.kind,
            label=u.label,
            zone_key=u.zone_key,
            items_count=count if u.kind == "items" else None,
            suggested_qty=qty,
            observed_at=ev.observed_at,
        )
        db.add(sug)
        db.flush()
        notify_material_suggestion(db, sug, material.name)
        created += 1
    db.commit()
    return MaterialObservationOut(
        event_id=ev.event_id, status="accepted", suggestions=created
    ), True
