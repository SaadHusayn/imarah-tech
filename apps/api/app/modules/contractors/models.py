import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Numeric, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.enums import ActiveStatus, ContractorType, ContractStatus, PaymentMethod, check_in
from app.common.models import Archivable, Audited, Base, TenantScoped, UUIDPk


class Contractor(UUIDPk, TenantScoped, Audited, Archivable, Base):
    __tablename__ = "contractors"
    __table_args__ = (
        CheckConstraint(check_in("type", ContractorType), name="type_valid"),
        CheckConstraint(check_in("status", ActiveStatus), name="status_valid"),
        Index(
            "uq_contractors_org_cnic",
            "organization_id",
            "cnic",
            unique=True,
            postgresql_where=text("cnic IS NOT NULL AND archived_at IS NULL"),
        ),
    )

    type: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    company_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    cnic: Mapped[str | None] = mapped_column(Text, nullable=True)
    ntn: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    email: Mapped[str | None] = mapped_column(Text, nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    trade_specialty: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="active")


class Contract(UUIDPk, TenantScoped, Audited, Archivable, Base):
    __tablename__ = "contracts"
    __table_args__ = (
        CheckConstraint(check_in("status", ContractStatus), name="status_valid"),
        CheckConstraint("agreed_amount >= 0", name="amount_non_negative"),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="dates_ordered",
        ),
    )

    contractor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("contractors.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    agreed_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="draft")


class ContractorPayment(UUIDPk, TenantScoped, Audited, Archivable, Base):
    """Record of a payment made to a contractor (no real money moves)."""

    __tablename__ = "contractor_payments"
    __table_args__ = (
        CheckConstraint(check_in("method", PaymentMethod), name="method_valid"),
        CheckConstraint("amount > 0", name="amount_positive"),
    )

    contract_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("contracts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    method: Mapped[str] = mapped_column(Text, nullable=False)
    reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
