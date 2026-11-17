import uuid
from datetime import date, datetime
from decimal import Decimal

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
from sqlalchemy.dialects.postgresql import UUID, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.common.enums import (
    PaymentAccountType,
    SkillLevel,
    Trade,
    WageType,
    WorkerStatus,
    check_in,
)
from app.common.models import Archivable, Audited, Base, TenantScoped, UUIDPk


class Worker(UUIDPk, TenantScoped, Audited, Archivable, Base):
    __tablename__ = "workers"
    __table_args__ = (
        CheckConstraint(check_in("trade", Trade), name="trade_valid"),
        CheckConstraint(check_in("skill_level", SkillLevel), name="skill_valid"),
        CheckConstraint(check_in("status", WorkerStatus), name="status_valid"),
        CheckConstraint(
            "payment_account_type IS NULL OR "
            + check_in("payment_account_type", PaymentAccountType),
            name="payment_account_type_valid",
        ),
        CheckConstraint(r"cnic ~ '^\d{5}-\d{7}-\d$'", name="cnic_format"),
        # Archived workers free their CNIC (a returning worker gets a new record).
        Index(
            "uq_workers_org_cnic",
            "organization_id",
            "cnic",
            unique=True,
            postgresql_where=text("archived_at IS NULL"),
        ),
    )

    contractor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("contractors.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    father_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    cnic: Mapped[str] = mapped_column(Text, nullable=False)
    phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    photo_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    trade: Mapped[str] = mapped_column(Text, nullable=False)
    skill_level: Mapped[str] = mapped_column(Text, nullable=False)
    emergency_contact_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    join_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="active")
    payment_account_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_account_number: Mapped[str | None] = mapped_column(Text, nullable=True)
    biometric_consent: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    biometric_consent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class WorkerWageRate(UUIDPk, TenantScoped, Audited, Base):
    """Wage history; the rate for a day is the latest effective_from <= that day (WRK-02)."""

    __tablename__ = "worker_wage_rates"
    __table_args__ = (
        CheckConstraint(check_in("wage_type", WageType), name="wage_type_valid"),
        CheckConstraint("rate > 0", name="rate_positive"),
        UniqueConstraint("worker_id", "effective_from", name="uq_wage_rates_worker_effective"),
    )

    worker_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    wage_type: Mapped[str] = mapped_column(Text, nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class WorkerAssignment(UUIDPk, TenantScoped, Audited, Base):
    """Worker on a project for a date range. A worker can never be on two projects at once (A-4)."""

    __tablename__ = "worker_assignments"
    __table_args__ = (
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="dates_ordered"),
        ExcludeConstraint(
            ("worker_id", "="),
            (text("daterange(start_date, end_date, '[]')"), "&&"),
            name="ex_worker_assignments_no_overlap",
            using="gist",
        ),
        Index("ix_worker_assignments_project_dates", "project_id", "start_date", "end_date"),
    )

    worker_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
