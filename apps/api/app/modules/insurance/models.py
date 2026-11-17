import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.enums import InsuranceScope, PolicyType, check_in
from app.common.models import Archivable, Audited, Base, TenantScoped, UUIDPk


class InsurancePolicy(UUIDPk, TenantScoped, Audited, Archivable, Base):
    """Worker-level or project-level policy (INS-01). Status is computed from dates (BR-INS-1)."""

    __tablename__ = "insurance_policies"
    __table_args__ = (
        CheckConstraint(check_in("scope", InsuranceScope), name="scope_valid"),
        CheckConstraint(check_in("policy_type", PolicyType), name="type_valid"),
        CheckConstraint(
            "(scope = 'worker' AND worker_id IS NOT NULL AND project_id IS NULL) OR "
            "(scope = 'project' AND project_id IS NOT NULL AND worker_id IS NULL)",
            name="scope_target",
        ),
        CheckConstraint("end_date >= start_date", name="dates_ordered"),
        CheckConstraint(
            "coverage_amount IS NULL OR coverage_amount >= 0", name="coverage_non_negative"
        ),
        CheckConstraint(
            "premium_amount IS NULL OR premium_amount >= 0", name="premium_non_negative"
        ),
    )

    scope: Mapped[str] = mapped_column(Text, nullable=False)
    worker_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workers.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    policy_type: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    policy_number: Mapped[str] = mapped_column(Text, nullable=False)
    coverage_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    premium_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    document_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class InsurancePolicyWorker(TenantScoped, Base):
    """Workers covered by a project group policy (INS-02)."""

    __tablename__ = "insurance_policy_workers"

    policy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("insurance_policies.id", ondelete="CASCADE"),
        primary_key=True,
    )
    worker_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workers.id", ondelete="CASCADE"), primary_key=True
    )
