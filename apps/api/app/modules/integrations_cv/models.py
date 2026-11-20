"""CV devices, cameras and raw attendance sightings (04-data-model.md §3.5, §3.11)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Audited, Base, TenantScoped, Timestamps, UUIDPk


class CvDevice(UUIDPk, TenantScoped, Audited, Base):
    """A CV service install (e.g. the site laptop). Authenticates with an API key."""

    __tablename__ = "cv_devices"

    name: Mapped[str] = mapped_column(Text, nullable=False)
    key_prefix: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    key_hash: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    service_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_heartbeat: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)


class CvDeviceProject(TenantScoped, Base):
    __tablename__ = "cv_device_projects"

    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cv_devices.id", ondelete="CASCADE"), primary_key=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )


class CvCamera(UUIDPk, TenantScoped, Timestamps, Base):
    __tablename__ = "cv_cameras"
    __table_args__ = (
        UniqueConstraint("device_id", "camera_id", name="uq_cv_cameras_device_camera"),
        CheckConstraint("role IN ('attendance', 'safety', 'materials')", name="role_valid"),
    )

    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cv_devices.id", ondelete="CASCADE"), nullable=False
    )
    camera_id: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    fps: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("0"))
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CvEnrollmentFailure(TenantScoped, Base):
    """Latest enrollment problem a device reported for a worker photo (cleared on photo change)."""

    __tablename__ = "cv_enrollment_failures"

    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cv_devices.id", ondelete="CASCADE"), primary_key=True
    )
    worker_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workers.id", ondelete="CASCADE"), primary_key=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CvSighting(UUIDPk, TenantScoped, Base):
    """Every attendance event received from a device, applied or not (audit trail, BR-ATT-3)."""

    __tablename__ = "cv_sightings"
    __table_args__ = (
        CheckConstraint("liveness IN ('passed', 'failed', 'not_checked')", name="liveness_valid"),
        CheckConstraint(
            "direction IS NULL OR direction IN ('entry', 'exit')", name="direction_valid"
        ),
        Index("ix_cv_sightings_project_worker_seen", "project_id", "worker_id", "seen_at"),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cv_devices.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    worker_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workers.id", ondelete="CASCADE"), nullable=False
    )
    camera_id: Mapped[str] = mapped_column(Text, nullable=False)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    direction: Mapped[str | None] = mapped_column(Text, nullable=True)
    id_confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    liveness: Mapped[str] = mapped_column(Text, nullable=False)
    applied: Mapped[bool] = mapped_column(Boolean, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CvClosedDay(TenantScoped, Base):
    """Marks that the end-of-day job finished for a project/day (idempotent catch-up)."""

    __tablename__ = "cv_closed_days"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    work_date: Mapped[date] = mapped_column(Date, primary_key=True)
    closed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CvMaterialZone(UUIDPk, TenantScoped, Timestamps, Base):
    """A storage area drawn on a materials camera's picture (D-063). Box = 0-1 fractions."""

    __tablename__ = "cv_material_zones"
    __table_args__ = (
        UniqueConstraint("project_id", "camera_id", "zone_key", name="uq_cv_material_zones_key"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    camera_id: Mapped[str] = mapped_column(Text, nullable=False)
    zone_key: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    box: Mapped[list[float]] = mapped_column(JSONB, nullable=False)
    material_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("materials.id", ondelete="SET NULL"), nullable=True
    )
    # latest state reported by the camera
    status: Mapped[str | None] = mapped_column(Text, nullable=True)
    sees: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CvMaterialObservation(UUIDPk, TenantScoped, Base):
    """One report from a materials camera: counts per label, zone states, items that went used."""

    __tablename__ = "cv_material_observations"
    __table_args__ = (
        Index("ix_cv_material_obs_project_camera_at", "project_id", "camera_id", "observed_at"),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cv_devices.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    camera_id: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    counts: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    zones: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    used: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    snapshot_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
