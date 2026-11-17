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
from sqlalchemy.dialects.postgresql import DATERANGE, JSONB, UUID, ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, mapped_column

from app.common.enums import (
    LineItemType,
    PaymentMethod,
    PayrollScope,
    PayrollStatus,
    WageType,
    check_in,
)
from app.common.models import Archivable, Audited, Base, TenantScoped, UUIDPk


class PayrollRun(UUIDPk, TenantScoped, Audited, Base):
    """Payroll for one project and pay period, for either direct hires or one contractor's crew."""

    __tablename__ = "payroll_runs"
    __table_args__ = (
        CheckConstraint(check_in("scope", PayrollScope), name="scope_valid"),
        CheckConstraint(check_in("status", PayrollStatus), name="status_valid"),
        CheckConstraint("period_end >= period_start", name="period_ordered"),
        CheckConstraint(
            "(scope = 'contractor') = (contractor_id IS NOT NULL)", name="contractor_matches_scope"
        ),
        Index("ix_payroll_runs_project_period", "project_id", "period_start"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    scope: Mapped[str] = mapped_column(Text, nullable=False)
    contractor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("contractors.id", ondelete="RESTRICT"), nullable=True
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="draft")
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Fingerprint of the attendance used at generation; finalize refuses if it changed.
    attendance_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finalized_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    totals: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class PayrollLine(UUIDPk, TenantScoped, Base):
    __tablename__ = "payroll_lines"
    __table_args__ = (
        UniqueConstraint("run_id", "worker_id", name="uq_payroll_lines_run_worker"),
        CheckConstraint(check_in("wage_type", WageType), name="wage_type_valid"),
        CheckConstraint("net_amount >= 0", name="net_non_negative"),
        CheckConstraint(
            "payment_method IS NULL OR " + check_in("payment_method", PaymentMethod),
            name="payment_method_valid",
        ),
        # A worker is never paid twice for the same day on the same project (PAY-06).
        # project_id is part of the key: a worker who moved sites mid-period gets one line
        # per project, covering disjoint assignment days.
        ExcludeConstraint(
            ("worker_id", "="),
            ("project_id", "="),
            ("period", "&&"),
            name="ex_payroll_lines_no_overlap",
            using="gist",
        ),
    )

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("payroll_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    worker_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    period: Mapped[Range[date]] = mapped_column(DATERANGE, nullable=False)
    wage_type: Mapped[str] = mapped_column(Text, nullable=False)
    days_present: Mapped[Decimal] = mapped_column(
        Numeric(5, 1), nullable=False, server_default=text("0")
    )
    days_half: Mapped[Decimal] = mapped_column(
        Numeric(5, 1), nullable=False, server_default=text("0")
    )
    days_absent: Mapped[Decimal] = mapped_column(
        Numeric(5, 1), nullable=False, server_default=text("0")
    )
    days_leave: Mapped[Decimal] = mapped_column(
        Numeric(5, 1), nullable=False, server_default=text("0")
    )
    days_unmarked: Mapped[Decimal] = mapped_column(
        Numeric(5, 1), nullable=False, server_default=text("0")
    )
    overtime_hours: Mapped[Decimal] = mapped_column(
        Numeric(6, 1), nullable=False, server_default=text("0")
    )
    base_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default=text("0")
    )
    overtime_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default=text("0")
    )
    additions_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default=text("0")
    )
    deductions_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default=text("0")
    )
    advance_recovery_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default=text("0")
    )
    net_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default=text("0")
    )
    calc_breakdown: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    paid_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    payment_method: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_reference: Mapped[str | None] = mapped_column(Text, nullable=True)


class PayrollLineItem(UUIDPk, TenantScoped, Audited, Base):
    __tablename__ = "payroll_line_items"
    __table_args__ = (
        CheckConstraint(check_in("type", LineItemType), name="type_valid"),
        CheckConstraint("amount > 0", name="amount_positive"),
    )

    line_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("payroll_lines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    advance_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("worker_advances.id", ondelete="RESTRICT"), nullable=True
    )
    # Auto items (advance recovery) are recomputed on regenerate; manual items are kept.
    auto: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class WorkerAdvance(UUIDPk, TenantScoped, Audited, Archivable, Base):
    """Cash advance (peshgi) given to a worker; recovered from later payroll (BR-PAY-7)."""

    __tablename__ = "worker_advances"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint(
            "recovered_amount >= 0 AND recovered_amount <= amount", name="recovered_range"
        ),
    )

    worker_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    given_on: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    recovered_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default=text("0")
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
