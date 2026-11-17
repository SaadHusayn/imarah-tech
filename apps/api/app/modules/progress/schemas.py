import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.common.enums import DprStatus, IssueCategory, MaterialUnit, TaskStatus, Weather


# ---- progress updates -----------------------------------------------------------
class ProgressCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_pct: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    effective_date: date
    note: str | None = Field(None, max_length=1000)


class ProgressOut(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    task_name: str
    previous_pct: Decimal
    new_pct: Decimal
    effective_date: date
    note: str | None
    is_late: bool
    photo_file_ids: list[uuid.UUID]
    created_at: datetime
    created_by: uuid.UUID | None
    created_by_name: str | None


class ProgressCreated(BaseModel):
    update: ProgressOut
    warning: str | None = Field(
        None, description="Set when a backdated % contradicts a later update (BR-PRG / PRG-03)"
    )


# ---- rollup --------------------------------------------------------------------
class TaskProgress(BaseModel):
    id: uuid.UUID
    name: str
    weight: Decimal
    progress_pct: Decimal
    status: TaskStatus
    planned_end: date | None
    is_overdue: bool
    last_update: date | None


class MilestoneProgress(BaseModel):
    id: uuid.UUID
    name: str
    weight_pct: Decimal
    progress_pct: Decimal
    tasks: list[TaskProgress]


class ProjectProgress(BaseModel):
    project_id: uuid.UUID
    progress_pct: Decimal
    time_elapsed_pct: Decimal
    on_track: bool
    overdue_tasks: int
    milestones: list[MilestoneProgress]


# ---- DPR -----------------------------------------------------------------------
class IssueIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: IssueCategory
    description: str = Field(min_length=1, max_length=1000)


class DprSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str | None = Field(None, max_length=5000)
    weather: Weather | None = None
    issues: list[IssueIn] = Field(default_factory=list, max_length=30)


class ManpowerGroup(BaseModel):
    label: str
    present: int
    half_day: int


class Manpower(BaseModel):
    total_present: int
    total_half_day: int
    absent: int
    leave: int
    by_trade: list[ManpowerGroup]
    by_employer: list[ManpowerGroup]


class MaterialUsed(BaseModel):
    material_id: uuid.UUID
    name: str
    unit: MaterialUnit
    quantity: Decimal


class DprPhotoOut(BaseModel):
    file_id: uuid.UUID
    caption: str | None


class DprOut(BaseModel):
    id: uuid.UUID | None = Field(description="Null when the report has not been started")
    project_id: uuid.UUID
    report_date: date
    status: DprStatus | None
    summary: str | None
    weather: Weather | None
    issues: list[IssueIn]
    manpower: Manpower
    materials_used: list[MaterialUsed]
    task_updates: list[ProgressOut]
    photos: list[DprPhotoOut]
    is_late: bool
    submitted_at: datetime | None
    reopen_reason: str | None
    editable: bool


class DprListItem(BaseModel):
    report_date: date
    status: DprStatus | None = Field(description="Null = missing (attendance exists, no report)")
    id: uuid.UUID | None
    is_late: bool
    issues: int
    headcount: int


class ReopenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=500)


def manpower_snapshot(m: Manpower) -> dict[str, Any]:
    return m.model_dump(mode="json")
