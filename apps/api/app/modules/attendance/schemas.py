import re
import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.common.enums import AttendanceSource, AttendanceStatus, Trade

_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _hhmm(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    v = v.strip()[:5]
    if not _HHMM.match(v):
        raise ValueError("Time must be HH:MM (24h)")
    return v


class RecordIn(BaseModel):
    """One worker's attendance for the day. Times are local (org timezone) HH:MM."""

    model_config = ConfigDict(extra="forbid")

    worker_id: uuid.UUID
    status: AttendanceStatus
    check_in: str | None = None
    check_out: str | None = None
    overtime_hours: Decimal = Field(Decimal("0"), ge=0, le=24, max_digits=4, decimal_places=1)
    notes: str | None = Field(None, max_length=500)

    @field_validator("check_in", "check_out")
    @classmethod
    def valid_time(cls, v: str | None) -> str | None:
        return _hhmm(v)

    @model_validator(mode="after")
    def consistent(self) -> "RecordIn":
        if self.status in (AttendanceStatus.ABSENT, AttendanceStatus.LEAVE):
            self.check_in = self.check_out = None
            self.overtime_hours = Decimal("0")
        if self.check_in and self.check_out and self.check_out < self.check_in:
            raise ValueError("check_out must be after check_in")
        return self


class SheetSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    records: list[RecordIn] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def unique_workers(self) -> "SheetSave":
        ids = [r.worker_id for r in self.records]
        if len(ids) != len(set(ids)):
            raise ValueError("Each worker may appear only once")
        return self


class RecordOut(BaseModel):
    status: AttendanceStatus
    check_in: str | None
    check_out: str | None
    overtime_hours: Decimal
    source: AttendanceSource
    cv_confidence: Decimal | None
    flags: list[str]
    notes: str | None


class SheetRow(BaseModel):
    worker_id: uuid.UUID
    full_name: str
    trade: Trade
    contractor_id: uuid.UUID | None
    contractor_name: str | None
    photo_thumb_url: str | None
    record: RecordOut | None
    locked: bool


class SheetSummary(BaseModel):
    assigned: int
    present: int
    half_day: int
    absent: int
    leave: int
    unmarked: int
    overtime_hours: Decimal


class Sheet(BaseModel):
    project_id: uuid.UUID
    date: date
    editable: bool = Field(description="Whether the caller may save this sheet")
    is_future: bool
    default_check_in: str
    default_check_out: str
    rows: list[SheetRow]
    summary: SheetSummary


class RangeRecord(BaseModel):
    worker_id: uuid.UUID
    full_name: str
    work_date: date
    record: RecordOut
    locked: bool
