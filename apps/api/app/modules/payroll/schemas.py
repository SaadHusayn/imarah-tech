import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.common.enums import (
    LineItemType,
    PaymentMethod,
    PayrollScope,
    PayrollStatus,
    Trade,
    WageType,
)


class RunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period_date: date = Field(
        description="Any date inside the pay period; snapped to the org's period"
    )
    notes: str | None = Field(None, max_length=1000)


class RunTotals(BaseModel):
    workers: int = 0
    base: Decimal = Decimal("0")
    overtime: Decimal = Decimal("0")
    additions: Decimal = Decimal("0")
    deductions: Decimal = Decimal("0")
    advance_recovery: Decimal = Decimal("0")
    net: Decimal = Decimal("0")
    paid_lines: int = 0
    payable_lines: int = 0
    unmarked_days: Decimal = Field(
        Decimal("0"),
        description="Working days with no saved attendance that were paid as zero (daily wage)",
    )


class RunOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    project_code: str
    project_name: str
    scope: PayrollScope
    contractor_id: uuid.UUID | None
    contractor_name: str | None
    period_start: date
    period_end: date
    status: PayrollStatus
    totals: RunTotals
    generated_at: datetime | None
    finalized_at: datetime | None
    notes: str | None
    created_at: datetime
    can_edit: bool = Field(description="Caller may change this run (items, regenerate, status)")


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: LineItemType
    amount: Decimal
    auto: bool
    advance_id: uuid.UUID | None
    note: str | None


class LineOut(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    worker_name: str
    trade: Trade
    wage_type: WageType
    days_present: Decimal
    days_half: Decimal
    days_absent: Decimal
    days_leave: Decimal
    days_unmarked: Decimal
    overtime_hours: Decimal
    base_amount: Decimal
    overtime_amount: Decimal
    additions_amount: Decimal
    deductions_amount: Decimal
    advance_recovery_amount: Decimal
    net_amount: Decimal
    paid_on: date | None
    payment_method: PaymentMethod | None
    payment_reference: str | None
    items: list[ItemOut]
    breakdown: dict[str, Any]


class RunDetail(RunOut):
    lines: list[LineOut]


class ItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["bonus", "allowance", "deduction"]
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    note: str | None = Field(None, max_length=300)


class MarkPaid(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paid_on: date
    method: PaymentMethod
    reference: str | None = Field(None, max_length=100)


class AdvanceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: uuid.UUID
    given_on: date
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    note: str | None = Field(None, max_length=300)


class AdvanceOut(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    project_id: uuid.UUID
    given_on: date
    amount: Decimal
    recovered_amount: Decimal
    remaining: Decimal
    note: str | None
    created_at: datetime
