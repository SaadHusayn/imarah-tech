"""CV integration contract v1 — Pydantic mirror of docs/cv-spec-for-ayaan.md §6.

Single source of truth in code: used by the mock backend (Phase 0) and the real
endpoints (Phase 5). If this changes, update the spec doc in the same commit.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

ViolationType = Literal["no_helmet", "no_vest", "no_boots", "no_gloves", "no_mask", "no_harness"]
PpeItemCode = Literal["helmet", "vest", "boots", "gloves", "mask", "harness"]
Liveness = Literal["passed", "failed", "not_checked"]
CameraRole = Literal["attendance", "safety"]
EnrollmentFailureReason = Literal[
    "no_face_detected", "multiple_faces", "photo_download_failed", "low_quality"
]
RejectReason = Literal[
    "worker_not_found",
    "worker_not_assigned",
    "project_not_allowed",
    "invalid_timestamp",
    "validation_error",
]


class _In(BaseModel):
    # Inbound: ignore unknown fields so CV can add fields without breaking us (spec §6.0).
    model_config = ConfigDict(extra="ignore")


# ---- §6.2 config -----------------------------------------------------------
class CvProjectSettings(BaseModel):
    match_threshold: Decimal
    confirm_seconds: int
    cooldown_minutes: int
    min_face_px: int
    attendance_throttle_seconds: int


class CvProjectConfig(BaseModel):
    project_id: uuid.UUID
    name: str
    timezone: str
    required_ppe: list[PpeItemCode]
    settings: CvProjectSettings


class CvConfigOut(BaseModel):
    device_id: uuid.UUID
    device_name: str
    server_time: datetime
    projects: list[CvProjectConfig]


# ---- §6.3 heartbeat --------------------------------------------------------
class HeartbeatCamera(_In):
    camera_id: str = Field(min_length=1, max_length=64)
    role: CameraRole
    status: Literal["online", "offline"]
    fps: float = Field(ge=0)
    error: str | None = Field(None, max_length=500)


class HeartbeatGallery(_In):
    project_id: uuid.UUID
    enrolled: int = Field(ge=0)
    last_sync: AwareDatetime | None = None


class EnrollmentFailure(_In):
    worker_id: uuid.UUID
    reason: EnrollmentFailureReason


class HeartbeatIn(_In):
    sent_at: AwareDatetime
    service_version: str = Field(max_length=50)
    cameras: list[HeartbeatCamera] = Field(default_factory=list, max_length=50)
    gallery: HeartbeatGallery | None = None
    enrollment_failures: list[EnrollmentFailure] = Field(default_factory=list, max_length=1000)
    outbox_pending: int = Field(0, ge=0)


# ---- §6.4 workers ----------------------------------------------------------
class CvWorker(BaseModel):
    worker_id: uuid.UUID
    full_name: str
    trade: str | None = None
    contractor_name: str | None = None
    status: Literal["active", "inactive", "left"]
    assigned_to_project: bool
    biometric_consent: bool
    photo_url: str | None
    photo_updated_at: datetime | None


class CvWorkersOut(BaseModel):
    server_time: datetime
    workers: list[CvWorker]


# ---- §6.6 attendance events ------------------------------------------------
class AttendanceEvent(_In):
    event_id: uuid.UUID
    project_id: uuid.UUID
    camera_id: str = Field(min_length=1, max_length=64)
    worker_id: uuid.UUID
    id_confidence: float = Field(ge=0, le=1)
    liveness: Liveness
    seen_at: AwareDatetime


class AttendanceEventsIn(_In):
    events: list[AttendanceEvent] = Field(min_length=1, max_length=100)


class EventResult(BaseModel):
    event_id: uuid.UUID
    status: Literal["accepted", "duplicate", "rejected"]
    reason: RejectReason | None = None


class AttendanceEventsOut(BaseModel):
    results: list[EventResult]


# ---- §6.7 safety events ----------------------------------------------------
class PpeObservation(_In):
    present: bool
    confidence: float = Field(ge=0, le=1)


class BoundingBox(_In):
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    w: int = Field(gt=0)
    h: int = Field(gt=0)
    frame_w: int = Field(gt=0)
    frame_h: int = Field(gt=0)


class SafetyEvent(_In):
    event_id: uuid.UUID
    project_id: uuid.UUID
    camera_id: str = Field(min_length=1, max_length=64)
    track_id: str = Field(min_length=1, max_length=128)
    detected_at: AwareDatetime
    violation_duration_seconds: float = Field(ge=0)
    violations: list[ViolationType] = Field(min_length=1)
    ppe: dict[PpeItemCode, PpeObservation]
    person_bbox: BoundingBox
    worker_id: uuid.UUID | None
    id_confidence: float | None = Field(None, ge=0, le=1)
    face_px: int | None = Field(None, ge=0)


class SafetyEventOut(BaseModel):
    event_id: uuid.UUID
    status: Literal["accepted", "duplicate"]
    violation_id: uuid.UUID | None = None


MAX_SNAPSHOT_BYTES = 1024 * 1024  # spec §4.3 S9
