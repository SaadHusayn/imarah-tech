import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.enums import MaterialCategory, MaterialTxnType, MaterialUnit, check_in
from app.common.models import Archivable, Audited, Base, TenantScoped, UUIDPk


class Material(UUIDPk, TenantScoped, Audited, Archivable, Base):
    """Organization-wide material catalog (MAT-01)."""

    __tablename__ = "materials"
    __table_args__ = (
        CheckConstraint(check_in("category", MaterialCategory), name="category_valid"),
        CheckConstraint(check_in("unit", MaterialUnit), name="unit_valid"),
        CheckConstraint(
            "default_unit_price IS NULL OR default_unit_price >= 0", name="price_non_negative"
        ),
        CheckConstraint("reorder_level IS NULL OR reorder_level >= 0", name="reorder_non_negative"),
        Index(
            "uq_materials_org_name_unit",
            "organization_id",
            func.lower(text("name")),
            "unit",
            unique=True,
            postgresql_where=text("archived_at IS NULL"),
        ),
    )

    name: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    unit: Mapped[str] = mapped_column(Text, nullable=False)
    default_unit_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    reorder_level: Mapped[Decimal | None] = mapped_column(Numeric(14, 3), nullable=True)


class Supplier(UUIDPk, TenantScoped, Audited, Archivable, Base):
    __tablename__ = "suppliers"

    name: Mapped[str] = mapped_column(Text, nullable=False)
    contact_person: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    email: Mapped[str | None] = mapped_column(Text, nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ProjectMaterialPlan(TenantScoped, Audited, Base):
    """Planned quantity (BOQ) and optional reorder level per project/material (MAT-05/06)."""

    __tablename__ = "project_material_plans"
    __table_args__ = (
        CheckConstraint("planned_qty IS NULL OR planned_qty >= 0", name="planned_non_negative"),
        CheckConstraint("reorder_level IS NULL OR reorder_level >= 0", name="reorder_non_negative"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("materials.id", ondelete="RESTRICT"), primary_key=True
    )
    planned_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 3), nullable=True)
    reorder_level: Mapped[Decimal | None] = mapped_column(Numeric(14, 3), nullable=True)


class ProjectMaterialStock(TenantScoped, Base):
    """Cached balance; the database refuses to let it go negative (BR-MAT-1)."""

    __tablename__ = "project_material_stock"
    __table_args__ = (CheckConstraint("balance >= 0", name="balance_non_negative"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("materials.id", ondelete="RESTRICT"), primary_key=True
    )
    balance: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default=text("0")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class MaterialTransaction(UUIDPk, TenantScoped, Audited, Base):
    """Immutable stock movement. Corrections are new `adjusted` rows."""

    __tablename__ = "material_transactions"
    __table_args__ = (
        CheckConstraint(check_in("type", MaterialTxnType), name="type_valid"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price IS NULL OR unit_price >= 0", name="price_non_negative"),
        CheckConstraint("type <> 'adjusted' OR reason IS NOT NULL", name="adjust_needs_reason"),
        Index("ix_material_txn_project_material_date", "project_id", "material_id", "txn_date"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("materials.id", ondelete="RESTRICT"), nullable=False
    )
    type: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    # + received / transfer_in / adjust up; − consumed / returned / transfer_out / adjust down
    signed_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    total_cost: Mapped[Decimal | None] = mapped_column(
        Numeric(16, 2), Computed("round(quantity * unit_price, 2)", persisted=True)
    )
    txn_date: Mapped[date] = mapped_column(Date, nullable=False)
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=True
    )
    challan_no: Mapped[str | None] = mapped_column(Text, nullable=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    transfer_group_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    counterpart_project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
