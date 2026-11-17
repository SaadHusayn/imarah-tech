import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.enums import AttendanceSource, AttendanceStatus, check_in
from app.common.models import Audited, Base, TenantScoped, UUIDPk


class AttendanceRecord(UUIDPk, TenantScoped, Audited, Base):
    """One record per worker, project and calendar day (BR-ATT-1)."""

    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("worker_id", "project_id", "work_date", name="uq_attendance_worker_day"),
        CheckConstraint(check_in("status", AttendanceStatus), name="status_valid"),
        CheckConstraint(check_in("source", AttendanceSource), name="source_valid"),
        CheckConstraint(
            "check_out IS NULL OR check_in IS NULL OR check_out >= check_in", name="times_ordered"
        ),
        CheckConstraint("overtime_hours >= 0 AND overtime_hours <= 24", name="overtime_range"),
        Index("ix_attendance_project_date", "organization_id", "project_id", "work_date"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    worker_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    check_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    check_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    overtime_hours: Mapped[Decimal] = mapped_column(
        Numeric(4, 1), nullable=False, server_default=text("0")
    )
    source: Mapped[str] = mapped_column(Text, nullable=False, server_default="manual")
    cv_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    flags: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Set when a finalized payroll run covers this day (BR-ATT-7); read-only from then on.
    locked_by_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payroll_runs.id", ondelete="SET NULL"), nullable=True
    )
