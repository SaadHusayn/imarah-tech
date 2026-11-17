import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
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
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.enums import DprStatus, IssueCategory, Weather, check_in
from app.common.models import Audited, Base, TenantScoped, UUIDPk


class ProgressUpdate(UUIDPk, TenantScoped, Audited, Base):
    """History of a task's % complete. Current % = latest effective_date (BR-PRG-1)."""

    __tablename__ = "progress_updates"
    __table_args__ = (
        CheckConstraint("new_pct >= 0 AND new_pct <= 100", name="new_pct_range"),
        CheckConstraint("previous_pct >= 0 AND previous_pct <= 100", name="previous_pct_range"),
        Index("ix_progress_updates_task_effective", "task_id", "effective_date"),
        Index("ix_progress_updates_project_date", "project_id", "effective_date"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    previous_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    new_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_late: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


class ProgressUpdatePhoto(TenantScoped, Base):
    __tablename__ = "progress_update_photos"

    update_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("progress_updates.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="CASCADE"), primary_key=True
    )


class DailyReport(UUIDPk, TenantScoped, Audited, Base):
    """Daily progress report (DPR) — one per project per day (PRG-04)."""

    __tablename__ = "daily_reports"
    __table_args__ = (
        UniqueConstraint("project_id", "report_date", name="uq_daily_reports_project_date"),
        CheckConstraint(check_in("status", DprStatus), name="status_valid"),
        CheckConstraint("weather IS NULL OR " + check_in("weather", Weather), name="weather_valid"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    weather: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Snapshots taken at submit so the report never changes afterwards.
    manpower: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    materials_used: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reopened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reopened_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reopen_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_late: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


class DprIssue(UUIDPk, TenantScoped, Base):
    __tablename__ = "dpr_issues"
    __table_args__ = (CheckConstraint(check_in("category", IssueCategory), name="category_valid"),)

    daily_report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("daily_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)


class DprPhoto(TenantScoped, Base):
    __tablename__ = "dpr_photos"

    daily_report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("daily_reports.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="CASCADE"), primary_key=True
    )
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
