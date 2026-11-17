import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.common.enums import InsuranceScope, PolicyStatus, PolicyType, Trade
from app.common.validators import blank_to_none


class PolicyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: InsuranceScope
    worker_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    policy_type: PolicyType
    provider: str = Field(min_length=1, max_length=200)
    policy_number: str = Field(min_length=1, max_length=100)
    coverage_amount: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    premium_amount: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    start_date: date
    end_date: date
    notes: str | None = Field(None, max_length=1000)

    @field_validator("notes")
    @classmethod
    def strip_notes(cls, v: str | None) -> str | None:
        return blank_to_none(v)

    @model_validator(mode="after")
    def check(self) -> "PolicyCreate":
        if self.end_date < self.start_date:
            raise ValueError("End date must be on or after the start date")
        if self.scope == InsuranceScope.WORKER and (
            self.worker_id is None or self.project_id is not None
        ):
            raise ValueError("A worker policy needs worker_id (and no project_id)")
        if self.scope == InsuranceScope.PROJECT and (
            self.project_id is None or self.worker_id is not None
        ):
            raise ValueError("A project policy needs project_id (and no worker_id)")
        return self


class PolicyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_type: PolicyType | None = None
    provider: str | None = Field(None, min_length=1, max_length=200)
    policy_number: str | None = Field(None, min_length=1, max_length=100)
    coverage_amount: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    premium_amount: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    start_date: date | None = None
    end_date: date | None = None
    notes: str | None = Field(None, max_length=1000)


class PolicyOut(BaseModel):
    id: uuid.UUID
    scope: InsuranceScope
    worker_id: uuid.UUID | None
    worker_name: str | None
    project_id: uuid.UUID | None
    project_code: str | None
    project_name: str | None
    policy_type: PolicyType
    provider: str
    policy_number: str
    coverage_amount: Decimal | None
    premium_amount: Decimal | None
    start_date: date
    end_date: date
    status: PolicyStatus
    days_to_expiry: int
    document_file_id: uuid.UUID | None
    notes: str | None
    covered_worker_count: int
    can_edit: bool
    created_at: datetime


class CoveredWorkersUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    worker_ids: list[uuid.UUID] = Field(max_length=2000)


class WorkerBrief(BaseModel):
    worker_id: uuid.UUID
    full_name: str
    trade: Trade
    contractor_name: str | None
