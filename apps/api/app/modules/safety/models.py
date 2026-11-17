import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.enums import (
    AttendanceSource,
    IncidentStatus,
    IncidentType,
    Severity,
    ViolationStatus,
    ViolationType,
    check_in,
)
from app.common.models import Audited, Base, TenantScoped, UUIDPk

_VIOLATION_TYPES = ", ".join(f"'{v.value}'" for v in ViolationType)


class SafetyViolation(UUIDPk, TenantScoped, Audited, Base):
    """PPE violation, logged manually now and by the CV service later (SAF-01, D-016).

    worker_id NULL = anonymous (person not identified)."""

    __tablename__ = "safety_violations"
    __table_args__ = (
        CheckConstraint(check_in("status", ViolationStatus), name="status_valid"),
        CheckConstraint(check_in("source", AttendanceSource), name="source_valid"),
        CheckConstraint(
            "cardinality(violation_types) > 0 AND "
            f"violation_types <@ ARRAY[{_VIOLATION_TYPES}]::text[]",
            name="types_valid",
        ),
        Index("ix_safety_violations_project_detected", "project_id", "detected_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    worker_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    contractor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("contractors.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    violation_types: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False, server_default="manual")
    # CV fields (Phase 5); unused for manual entries.
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, unique=True
    )
    device_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    camera_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    track_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    id_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    ppe_details: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    person_bbox: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    violation_duration_seconds: Mapped[Decimal | None] = mapped_column(Numeric(6, 1), nullable=True)
    snapshot_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    face_crop_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="open")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class SafetyIncident(UUIDPk, TenantScoped, Audited, Base):
    """Accident / injury / near-miss log (SAF-04)."""

    __tablename__ = "safety_incidents"
    __table_args__ = (
        CheckConstraint(check_in("type", IncidentType), name="type_valid"),
        CheckConstraint(check_in("severity", Severity), name="severity_valid"),
        CheckConstraint(check_in("status", IncidentStatus), name="status_valid"),
        Index("ix_safety_incidents_project_occurred", "project_id", "occurred_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    location: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    immediate_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="open")
    violation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("safety_violations.id", ondelete="SET NULL"), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)


class IncidentWorker(TenantScoped, Base):
    __tablename__ = "incident_workers"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("safety_incidents.id", ondelete="CASCADE"), primary_key=True
    )
    worker_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workers.id", ondelete="CASCADE"), primary_key=True
    )
    injury_description: Mapped[str | None] = mapped_column(Text, nullable=True)


class IncidentPhoto(TenantScoped, Base):
    __tablename__ = "incident_photos"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("safety_incidents.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="CASCADE"), primary_key=True
    )
