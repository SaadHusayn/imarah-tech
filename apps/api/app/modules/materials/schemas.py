import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.common.enums import MaterialCategory, MaterialTxnType, MaterialUnit
from app.common.validators import blank_to_none

Qty = Field(gt=0, max_digits=14, decimal_places=3)


# ---- catalog ------------------------------------------------------------------
class MaterialCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    category: MaterialCategory
    unit: MaterialUnit
    default_unit_price: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    reorder_level: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=3)
    cv_label: str | None = Field(
        None, max_length=60, description="Materials camera label, e.g. 'cement bags'"
    )
    cv_units_per_item: Decimal | None = Field(None, gt=0, max_digits=14, decimal_places=3)

    @field_validator("cv_label")
    @classmethod
    def norm_label(cls, v: str | None) -> str | None:
        v = blank_to_none(v)
        return " ".join(v.lower().split()) if v else None


class MaterialUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=120)
    category: MaterialCategory | None = None
    unit: MaterialUnit | None = None
    default_unit_price: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    reorder_level: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=3)
    cv_label: str | None = Field(
        None, max_length=60, description="Materials camera label, e.g. 'cement bags'"
    )
    cv_units_per_item: Decimal | None = Field(None, gt=0, max_digits=14, decimal_places=3)

    @field_validator("cv_label")
    @classmethod
    def norm_label(cls, v: str | None) -> str | None:
        v = blank_to_none(v)
        return " ".join(v.lower().split()) if v else None


class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: MaterialCategory
    unit: MaterialUnit
    default_unit_price: Decimal | None
    reorder_level: Decimal | None
    cv_label: str | None
    cv_units_per_item: Decimal


class _SupplierFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact_person: str | None = Field(None, max_length=200)
    phone: str | None = Field(None, max_length=30)
    email: EmailStr | None = None
    address: str | None = Field(None, max_length=500)
    notes: str | None = Field(None, max_length=1000)

    @field_validator("contact_person", "phone", "address", "notes")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        return blank_to_none(v)


class SupplierCreate(_SupplierFields):
    name: str = Field(min_length=1, max_length=200)


class SupplierUpdate(_SupplierFields):
    name: str | None = Field(None, min_length=1, max_length=200)


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    contact_person: str | None
    phone: str | None
    email: str | None
    address: str | None
    notes: str | None


# ---- project stock --------------------------------------------------------------
class PlanItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    material_id: uuid.UUID
    planned_qty: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=3)
    reorder_level: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=3)


class PlansUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PlanItem] = Field(max_length=500)


class StockRow(BaseModel):
    material_id: uuid.UUID
    name: str
    category: MaterialCategory
    unit: MaterialUnit
    balance: Decimal
    received_qty: Decimal
    consumed_qty: Decimal
    planned_qty: Decimal | None
    used_pct_of_plan: Decimal | None = Field(description="consumed ÷ planned × 100")
    over_plan: bool
    reorder_level: Decimal | None
    low_stock: bool
    cost_to_date: Decimal
    avg_unit_cost: Decimal | None


class StockView(BaseModel):
    project_id: uuid.UUID
    budget: Decimal
    material_cost: Decimal
    cost_pct_of_budget: Decimal | None
    low_stock_count: int
    rows: list[StockRow]


# ---- transactions ---------------------------------------------------------------
class TxnCreate(BaseModel):
    """One stock movement. Required fields depend on type (validated below)."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["received", "consumed", "returned", "transfer", "adjusted"]
    material_id: uuid.UUID
    quantity: Decimal = Qty
    txn_date: date
    unit_price: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    supplier_id: uuid.UUID | None = None
    challan_no: str | None = Field(None, max_length=50)
    task_id: uuid.UUID | None = None
    to_project_id: uuid.UUID | None = Field(None, description="transfer only")
    direction: Literal["increase", "decrease"] | None = Field(None, description="adjusted only")
    reason: str | None = Field(None, max_length=300)
    note: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def per_type(self) -> "TxnCreate":
        if self.type == "transfer" and self.to_project_id is None:
            raise ValueError("to_project_id is required for a transfer")
        if self.type == "adjusted" and (self.direction is None or not (self.reason or "").strip()):
            raise ValueError("direction and reason are required for an adjustment")
        if self.type != "transfer" and self.to_project_id is not None:
            raise ValueError("to_project_id is only for transfers")
        if self.type != "consumed" and self.task_id is not None:
            raise ValueError("task_id is only for consumption")
        return self


class TxnOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    material_id: uuid.UUID
    material_name: str
    unit: MaterialUnit
    type: MaterialTxnType
    quantity: Decimal
    signed_quantity: Decimal
    unit_price: Decimal | None
    total_cost: Decimal | None
    txn_date: date
    supplier_id: uuid.UUID | None
    supplier_name: str | None
    challan_no: str | None
    task_id: uuid.UUID | None
    task_name: str | None
    counterpart_project_id: uuid.UUID | None
    counterpart_project_code: str | None
    reason: str | None
    note: str | None
    photo_file_id: uuid.UUID | None
    created_at: datetime
    created_by: uuid.UUID | None


# ---- materials camera (D-062, D-063) ------------------------------------------------------
class SuggestionOut(BaseModel):
    id: uuid.UUID
    material_id: uuid.UUID
    material_name: str
    unit: MaterialUnit
    camera_id: str
    kind: Literal["items", "zone"]
    label: str
    zone_key: str | None
    zone_name: str | None
    items_count: int | None
    suggested_qty: Decimal | None
    observed_at: datetime
    status: Literal["pending", "confirmed", "dismissed"]
    decided_by_name: str | None
    decided_at: datetime | None
    transaction_id: uuid.UUID | None
    snapshot_url: str | None


class SuggestionConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: Decimal = Qty
    txn_date: date
    task_id: uuid.UUID | None = None
    note: str | None = Field(None, max_length=500)


class CameraMaterialRow(BaseModel):
    material_id: uuid.UUID | None
    material_name: str | None
    label: str
    unit: MaterialUnit | None
    camera_present: int
    camera_used: int
    camera_qty: Decimal | None = Field(description="present items x units per item")
    ledger_balance: Decimal | None


class CameraZoneRow(BaseModel):
    camera_id: str
    zone_key: str
    name: str
    material_name: str | None
    status: str | None
    sees: str | None
    status_at: datetime | None


class CameraView(BaseModel):
    cameras: list[str]
    observed_at: datetime | None
    snapshot_url: str | None
    rows: list[CameraMaterialRow]
    zones: list[CameraZoneRow]
    pending_suggestions: int
