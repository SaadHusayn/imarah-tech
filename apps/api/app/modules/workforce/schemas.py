import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.common.enums import PaymentAccountType, SkillLevel, Trade, WageType, WorkerStatus
from app.common.validators import blank_to_none, normalise_cnic


class _WorkerFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    father_name: str | None = Field(None, max_length=200)
    phone: str | None = Field(None, max_length=30)
    emergency_contact_name: str | None = Field(None, max_length=200)
    emergency_contact_phone: str | None = Field(None, max_length=30)
    address: str | None = Field(None, max_length=500)
    payment_account_type: PaymentAccountType | None = None
    payment_account_number: str | None = Field(None, max_length=50)

    @field_validator(
        "father_name",
        "phone",
        "emergency_contact_name",
        "emergency_contact_phone",
        "address",
        "payment_account_number",
    )
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        return blank_to_none(v)


class WorkerCreate(_WorkerFields):
    full_name: str = Field(min_length=1, max_length=200)
    cnic: str = Field(max_length=20)
    contractor_id: uuid.UUID | None = Field(
        None, description="Null = direct hire. Ignored for contractor users (forced to own)."
    )
    trade: Trade
    skill_level: SkillLevel
    join_date: date
    status: WorkerStatus = WorkerStatus.ACTIVE
    biometric_consent: bool = False
    # Initial wage (WRK-01/02): becomes the first wage-rate row, effective from join_date.
    wage_type: WageType
    rate: Decimal = Field(gt=0, max_digits=14, decimal_places=2)

    @field_validator("cnic")
    @classmethod
    def cnic_format(cls, v: str) -> str:
        out = normalise_cnic(v)
        if out is None:
            raise ValueError("CNIC is required")
        return out


class WorkerUpdate(_WorkerFields):
    full_name: str | None = Field(None, min_length=1, max_length=200)
    cnic: str | None = Field(None, max_length=20)
    contractor_id: uuid.UUID | None = None
    trade: Trade | None = None
    skill_level: SkillLevel | None = None
    join_date: date | None = None
    status: WorkerStatus | None = None
    biometric_consent: bool | None = None

    @field_validator("cnic")
    @classmethod
    def cnic_format(cls, v: str | None) -> str | None:
        return normalise_cnic(v)


class WageInfo(BaseModel):
    wage_type: WageType
    rate: Decimal
    effective_from: date


class AssignmentInfo(BaseModel):
    assignment_id: uuid.UUID
    project_id: uuid.UUID
    project_code: str
    project_name: str
    start_date: date
    end_date: date | None


class WorkerOut(BaseModel):
    """Full view: org admin, site manager, owning contractor."""

    id: uuid.UUID
    full_name: str
    father_name: str | None
    cnic: str
    phone: str | None
    contractor_id: uuid.UUID | None
    contractor_name: str | None
    trade: Trade
    skill_level: SkillLevel
    emergency_contact_name: str | None
    emergency_contact_phone: str | None
    address: str | None
    join_date: date
    status: WorkerStatus
    payment_account_type: PaymentAccountType | None
    payment_account_number: str | None
    biometric_consent: bool
    photo_file_id: uuid.UUID | None
    photo_url: str | None = None
    photo_thumb_url: str | None = None
    current_wage: WageInfo | None = None
    current_assignment: AssignmentInfo | None = None
    created_at: datetime


class WorkerLimitedOut(BaseModel):
    """Viewer view (P2/NFR-05): no CNIC, phone, wages or payment details."""

    id: uuid.UUID
    full_name: str
    contractor_name: str | None
    trade: Trade
    skill_level: SkillLevel
    status: WorkerStatus
    photo_thumb_url: str | None = None
    current_assignment: AssignmentInfo | None = None


class WageRateCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    wage_type: WageType
    rate: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    effective_from: date
    note: str | None = Field(None, max_length=500)


class WageRateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    wage_type: WageType
    rate: Decimal
    effective_from: date
    note: str | None
    created_at: datetime


class AssignmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: uuid.UUID
    start_date: date
    end_date: date | None = None

    @model_validator(mode="after")
    def dates(self) -> "AssignmentCreate":
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("End date must be on or after the start date")
        return self


class AssignmentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    end_date: date | None


class AssignmentOut(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    project_id: uuid.UUID
    project_code: str
    project_name: str
    start_date: date
    end_date: date | None
    created_at: datetime
