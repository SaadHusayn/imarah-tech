import re
import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.common.enums import MilestoneStatus, PpeItem, ProjectStatus, Role, TaskStatus
from app.common.validators import blank_to_none

_CODE = re.compile(r"^[A-Z0-9][A-Z0-9-]{0,29}$")


def _check_dates(start: date | None, end: date | None, label: str) -> None:
    if start and end and end < start:
        raise ValueError(f"{label} end date must be on or after the start date")


# ---- projects ---------------------------------------------------------------
class _ProjectFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    client_name: str | None = Field(None, max_length=200)
    address: str | None = Field(None, max_length=500)
    latitude: Decimal | None = Field(None, ge=-90, le=90)
    longitude: Decimal | None = Field(None, ge=-180, le=180)
    geofence_radius_m: int | None = Field(500, gt=0, le=100_000)
    budget: Decimal = Field(Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    status: ProjectStatus = ProjectStatus.PLANNING
    cv_enabled: bool = False

    @field_validator("client_name", "address")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        return blank_to_none(v)


class ProjectCreate(_ProjectFields):
    code: str = Field(
        min_length=1, max_length=30, description="Unique per organization, e.g. GT-01"
    )
    start_date: date
    expected_end_date: date

    @field_validator("code")
    @classmethod
    def upper_code(cls, v: str) -> str:
        v = v.strip().upper()
        if not _CODE.match(v):
            raise ValueError("Code may contain letters, digits and dashes")
        return v

    @model_validator(mode="after")
    def dates(self) -> "ProjectCreate":
        _check_dates(self.start_date, self.expected_end_date, "Expected")
        return self


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(None, min_length=1, max_length=30)
    name: str | None = Field(None, min_length=1, max_length=200)
    client_name: str | None = Field(None, max_length=200)
    address: str | None = Field(None, max_length=500)
    latitude: Decimal | None = Field(None, ge=-90, le=90)
    longitude: Decimal | None = Field(None, ge=-180, le=180)
    geofence_radius_m: int | None = Field(None, gt=0, le=100_000)
    budget: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    status: ProjectStatus | None = None
    cv_enabled: bool | None = None
    start_date: date | None = None
    expected_end_date: date | None = None
    actual_end_date: date | None = None

    @field_validator("code")
    @classmethod
    def upper_code(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().upper()
        if not _CODE.match(v):
            raise ValueError("Code may contain letters, digits and dashes")
        return v


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    client_name: str | None
    address: str | None
    latitude: Decimal | None
    longitude: Decimal | None
    geofence_radius_m: int | None
    start_date: date
    expected_end_date: date
    actual_end_date: date | None
    budget: Decimal
    status: ProjectStatus
    cv_enabled: bool
    created_at: datetime


# ---- members & PPE ----------------------------------------------------------
class MemberOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    role: Role
    is_active: bool


class MembersUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_ids: list[uuid.UUID] = Field(max_length=200)


class PpeRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PpeItem] = Field(max_length=6)

    @field_validator("items")
    @classmethod
    def dedupe(cls, v: list[PpeItem]) -> list[PpeItem]:
        return sorted(set(v), key=list(PpeItem).index)


# ---- milestones -------------------------------------------------------------
class MilestoneCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    weight_pct: Decimal = Field(gt=0, le=100, max_digits=5, decimal_places=2)
    planned_start: date | None = None
    planned_end: date | None = None
    status: MilestoneStatus = MilestoneStatus.NOT_STARTED
    sort_order: int = 0

    @model_validator(mode="after")
    def dates(self) -> "MilestoneCreate":
        _check_dates(self.planned_start, self.planned_end, "Planned")
        return self


class MilestoneUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    weight_pct: Decimal | None = Field(None, gt=0, le=100, max_digits=5, decimal_places=2)
    planned_start: date | None = None
    planned_end: date | None = None
    actual_start: date | None = None
    actual_end: date | None = None
    status: MilestoneStatus | None = None
    sort_order: int | None = None


class MilestoneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    description: str | None
    weight_pct: Decimal
    planned_start: date | None
    planned_end: date | None
    actual_start: date | None
    actual_end: date | None
    status: MilestoneStatus
    sort_order: int
    task_count: int = 0


class MilestoneList(BaseModel):
    items: list[MilestoneOut]
    weights_total: Decimal
    weights_valid: bool = Field(description="True when active milestone weights sum to exactly 100")


# ---- tasks ------------------------------------------------------------------
class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    milestone_id: uuid.UUID
    contract_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    weight: Decimal = Field(Decimal("1"), gt=0, max_digits=6, decimal_places=2)
    planned_start: date | None = None
    planned_end: date | None = None
    status: TaskStatus = TaskStatus.NOT_STARTED
    sort_order: int = 0

    @model_validator(mode="after")
    def dates(self) -> "TaskCreate":
        _check_dates(self.planned_start, self.planned_end, "Planned")
        return self


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    milestone_id: uuid.UUID | None = None
    contract_id: uuid.UUID | None = None
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    weight: Decimal | None = Field(None, gt=0, max_digits=6, decimal_places=2)
    planned_start: date | None = None
    planned_end: date | None = None
    actual_start: date | None = None
    actual_end: date | None = None
    status: TaskStatus | None = None
    sort_order: int | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    milestone_id: uuid.UUID
    contract_id: uuid.UUID | None
    name: str
    description: str | None
    weight: Decimal
    planned_start: date | None
    planned_end: date | None
    actual_start: date | None
    actual_end: date | None
    status: TaskStatus
    progress_pct: Decimal
    sort_order: int
    is_overdue: bool = False
