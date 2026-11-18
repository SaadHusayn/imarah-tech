import uuid
from datetime import time
from decimal import Decimal
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CvSettings(BaseModel):
    """Defaults pushed to CV devices via /integrations/cv/config (cv-spec §6.2)."""

    # Recognition (cosine similarity of the face model, buffalo_l). Placeholders until
    # Ayaan's own-footage calibration (his specs.md §5d/5e): match 0.4, unknown 0.2, margin 0.1.
    match_threshold: Decimal = Field(Decimal("0.45"), ge=0, le=1)
    unknown_threshold: Decimal = Field(Decimal("0.25"), ge=0, le=1)
    margin: Decimal = Field(Decimal("0.10"), ge=0, le=1)
    confirm_frames: int = Field(3, ge=1, le=20)
    confirm_window_seconds: int = Field(5, ge=1, le=60)
    repeat_cooldown_seconds: int = Field(30, ge=0, le=3600)
    # Safety pipeline
    confirm_seconds: int = Field(5, ge=1, le=120)
    cooldown_minutes: int = Field(10, ge=1, le=240)
    min_face_px: int = Field(40, ge=10, le=500)
    attendance_throttle_seconds: int = Field(60, ge=5, le=3600)

    @model_validator(mode="after")
    def check_thresholds(self) -> "CvSettings":
        if self.unknown_threshold > self.match_threshold:
            raise ValueError("unknown_threshold must not exceed match_threshold")
        return self


class OrgSettings(BaseModel):
    """Organization-level business settings, stored as JSONB (docs/04-data-model.md §3.1)."""

    model_config = ConfigDict(extra="forbid")

    pay_period: Literal["weekly", "monthly"] = "weekly"
    week_start: int = Field(0, ge=0, le=6, description="0 = Monday … 6 = Sunday")
    work_days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5])
    shift_start: time = time(8, 0)
    shift_end: time = time(17, 0)
    break_minutes: int = Field(60, ge=0, le=240)
    ot_multiplier: Decimal = Field(Decimal("1.5"), ge=1, le=5)
    full_day_hours: Decimal = Field(Decimal("7"), gt=0, le=24)
    half_day_hours: Decimal = Field(Decimal("3.5"), gt=0, le=24)
    insurance_expiry_days: int = Field(30, ge=1, le=365)
    snapshot_retention_days: int = Field(90, ge=7, le=3650)
    cv: CvSettings = Field(default_factory=CvSettings)

    @field_validator("work_days")
    @classmethod
    def check_work_days(cls, v: list[int]) -> list[int]:
        days = sorted(set(v))
        if not days or any(d < 0 or d > 6 for d in days):
            raise ValueError("work_days must be a non-empty subset of 0..6")
        return days

    @model_validator(mode="after")
    def check_ranges(self) -> "OrgSettings":
        if self.shift_end <= self.shift_start:
            raise ValueError("shift_end must be after shift_start")
        if self.half_day_hours >= self.full_day_hours:
            raise ValueError("half_day_hours must be less than full_day_hours")
        return self

    @classmethod
    def from_db(cls, raw: dict[str, Any] | None) -> "OrgSettings":
        return cls.model_validate(raw or {})

    def to_db(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def _valid_timezone(v: str) -> str:
    try:
        ZoneInfo(v)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"Unknown timezone: {v}") from exc
    return v


class OrgOut(BaseModel):
    id: uuid.UUID
    name: str
    timezone: str
    currency: str
    logo_file_id: uuid.UUID | None
    logo_url: str | None
    settings: OrgSettings


class OrgSummary(BaseModel):
    id: uuid.UUID
    name: str
    timezone: str
    currency: str
    logo_url: str | None


class OrgUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=200)
    timezone: str | None = None
    currency: str | None = Field(None, min_length=3, max_length=3)
    # Partial settings; deep-merged into current settings, then fully re-validated.
    settings: dict[str, Any] | None = None

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, v: str | None) -> str | None:
        return _valid_timezone(v) if v else v

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str | None) -> str | None:
        return v.upper() if v else v
