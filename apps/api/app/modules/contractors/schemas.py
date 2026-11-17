import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.common.enums import ActiveStatus, ContractorType, ContractStatus, PaymentMethod
from app.common.validators import blank_to_none, normalise_cnic


# ---- contractors ------------------------------------------------------------
class _ContractorFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str | None = Field(None, max_length=200)
    cnic: str | None = Field(None, max_length=20)
    ntn: str | None = Field(None, max_length=30)
    phone: str | None = Field(None, max_length=30)
    email: EmailStr | None = None
    address: str | None = Field(None, max_length=500)
    trade_specialty: str | None = Field(None, max_length=100)

    @field_validator("company_name", "ntn", "phone", "address", "trade_specialty")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        return blank_to_none(v)

    @field_validator("cnic")
    @classmethod
    def cnic_format(cls, v: str | None) -> str | None:
        return normalise_cnic(v)


class ContractorCreate(_ContractorFields):
    type: ContractorType
    name: str = Field(min_length=1, max_length=200)
    status: ActiveStatus = ActiveStatus.ACTIVE

    @model_validator(mode="after")
    def firm_needs_company(self) -> "ContractorCreate":
        if self.type == ContractorType.FIRM and not self.company_name:
            raise ValueError("company_name is required for a firm")
        return self


class ContractorUpdate(_ContractorFields):
    type: ContractorType | None = None
    name: str | None = Field(None, min_length=1, max_length=200)
    status: ActiveStatus | None = None


class ContractorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: ContractorType
    name: str
    company_name: str | None
    cnic: str | None
    ntn: str | None
    phone: str | None
    email: str | None
    address: str | None
    trade_specialty: str | None
    status: ActiveStatus
    created_at: datetime
    login_user_id: uuid.UUID | None = None
    login_email: str | None = None
    worker_count: int = 0


class ContractorLoginCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    full_name: str | None = Field(None, max_length=200, description="Defaults to contractor name")


# ---- contracts --------------------------------------------------------------
class ContractCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contractor_id: uuid.UUID
    project_id: uuid.UUID
    title: str = Field(min_length=1, max_length=200)
    scope: str | None = Field(None, max_length=5000)
    agreed_amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    start_date: date | None = None
    end_date: date | None = None
    status: ContractStatus = ContractStatus.DRAFT

    @model_validator(mode="after")
    def dates(self) -> "ContractCreate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("End date must be on or after the start date")
        return self


class ContractUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(None, min_length=1, max_length=200)
    scope: str | None = Field(None, max_length=5000)
    agreed_amount: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    start_date: date | None = None
    end_date: date | None = None
    status: ContractStatus | None = None


class ContractOut(BaseModel):
    id: uuid.UUID
    contractor_id: uuid.UUID
    contractor_name: str
    project_id: uuid.UUID
    project_name: str
    project_code: str
    title: str
    scope: str | None
    agreed_amount: Decimal
    paid_amount: Decimal
    balance: Decimal
    start_date: date | None
    end_date: date | None
    status: ContractStatus
    created_at: datetime


# ---- payments ---------------------------------------------------------------
class PaymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paid_on: date
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    method: PaymentMethod
    reference: str | None = Field(None, max_length=100)
    note: str | None = Field(None, max_length=1000)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    contract_id: uuid.UUID
    paid_on: date
    amount: Decimal
    method: PaymentMethod
    reference: str | None
    note: str | None
    created_at: datetime
    created_by: uuid.UUID | None
