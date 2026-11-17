import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.common.enums import (
    AttendanceSource,
    IncidentStatus,
    IncidentType,
    Severity,
    ViolationStatus,
    ViolationType,
)


class ViolationCreate(BaseModel):
    """Manual entry by a site manager (SAF-02)."""

    model_config = ConfigDict(extra="forbid")

    worker_id: uuid.UUID | None = Field(None, description="Null = person not identified")
    violation_types: list[ViolationType] = Field(min_length=1, max_length=6)
    detected_at: AwareDatetime
    description: str | None = Field(None, max_length=1000)

    @field_validator("violation_types")
    @classmethod
    def dedupe(cls, v: list[ViolationType]) -> list[ViolationType]:
        return sorted(set(v), key=list(ViolationType).index)


class ViolationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ViolationStatus | None = None
    worker_id: uuid.UUID | None = Field(None, description="Tag the person (SAF-03)")
    resolution_note: str | None = Field(None, max_length=1000)


class ViolationOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    worker_id: uuid.UUID | None
    worker_name: str | None
    contractor_id: uuid.UUID | None
    contractor_name: str | None
    violation_types: list[ViolationType]
    detected_at: datetime
    source: AttendanceSource
    id_confidence: Decimal | None
    camera_id: str | None
    snapshot_file_id: uuid.UUID | None
    snapshot_thumb_url: str | None
    status: ViolationStatus
    reviewed_at: datetime | None
    resolution_note: str | None
    description: str | None
    can_edit: bool


class IncidentWorkerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    worker_id: uuid.UUID
    injury_description: str | None = Field(None, max_length=500)


class IncidentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: IncidentType
    severity: Severity
    occurred_at: AwareDatetime
    location: str | None = Field(None, max_length=200)
    description: str = Field(min_length=1, max_length=5000)
    immediate_action: str | None = Field(None, max_length=2000)
    violation_id: uuid.UUID | None = None
    workers: list[IncidentWorkerIn] = Field(default_factory=list, max_length=100)


class IncidentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: IncidentStatus | None = None
    severity: Severity | None = None
    location: str | None = Field(None, max_length=200)
    description: str | None = Field(None, min_length=1, max_length=5000)
    immediate_action: str | None = Field(None, max_length=2000)
    workers: list[IncidentWorkerIn] | None = None


class IncidentWorkerOut(BaseModel):
    worker_id: uuid.UUID
    full_name: str
    injury_description: str | None


class IncidentOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    type: IncidentType
    severity: Severity
    occurred_at: datetime
    location: str | None
    description: str
    immediate_action: str | None
    status: IncidentStatus
    violation_id: uuid.UUID | None
    workers: list[IncidentWorkerOut]
    photo_file_ids: list[uuid.UUID]
    closed_at: datetime | None
    created_at: datetime
    can_edit: bool


class CountRow(BaseModel):
    key: str
    label: str
    count: int


class ComplianceDay(BaseModel):
    day: date
    headcount: int
    violators: int
    compliance_pct: Decimal


class SafetySummary(BaseModel):
    project_id: uuid.UUID
    start: date
    end: date
    violations: int
    open_violations: int
    anonymous_share_pct: Decimal | None
    by_type: list[CountRow]
    by_contractor: list[CountRow]
    repeat_offenders: list[CountRow]
    open_incidents: int
    incidents: int
    days_since_last_injury: int | None
    compliance_pct: Decimal | None
    compliance_by_day: list[ComplianceDay]
