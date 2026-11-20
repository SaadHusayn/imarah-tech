"""CV integration contract v1 — Pydantic mirror of docs/cv-spec-for-ayaan.md §6.

Single source of truth in code: used by the mock backend (Phase 0) and the real
endpoints (Phase 5). If this changes, update the spec doc in the same commit.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

ViolationType = Literal["no_helmet", "no_vest", "no_boots", "no_gloves", "no_mask", "no_harness"]
PpeItemCode = Literal["helmet", "vest", "boots", "gloves", "mask", "harness"]
Liveness = Literal["passed", "failed", "not_checked"]
CameraRole = Literal["attendance", "safety", "materials"]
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
    unknown_threshold: Decimal = Decimal("0.25")
    margin: Decimal = Decimal("0.10")
    confirm_frames: int = 3
    confirm_window_seconds: int = 5
    repeat_cooldown_seconds: int = 30
    confirm_seconds: int
    cooldown_minutes: int
    min_face_px: int
    attendance_throttle_seconds: int


class CvMaterialRef(BaseModel):
    """v1.2: catalogue materials the materials camera can map detections to (D-063)."""

    material_id: uuid.UUID
    name: str
    unit: str
    cv_label: str | None
    units_per_item: Decimal


class CvProjectConfig(BaseModel):
    project_id: uuid.UUID
    name: str
    timezone: str
    required_ppe: list[PpeItemCode]
    settings: CvProjectSettings
    materials: list[CvMaterialRef] = Field(default_factory=list)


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
    # v1.1 (additive): set when the station has an entry/exit toggle (Ayaan's sessions).
    # null = old rule: first sighting of the day = check-in, last = check-out.
    direction: Literal["entry", "exit"] | None = None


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


# ---- v1.2 materials camera (D-062, D-063) --------------------------------------------
ZoneKey = Field(min_length=1, max_length=16, pattern=r"^[A-Za-z0-9_-]+$")


class MaterialZone(BaseModel):
    model_config = ConfigDict(extra="ignore")

    zone_key: str = ZoneKey
    name: str = Field(min_length=1, max_length=60)
    box: list[float] = Field(min_length=4, max_length=4, description="x1, y1, x2, y2 as 0-1")
    material_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def box_valid(self) -> "MaterialZone":
        x1, y1, x2, y2 = self.box
        if not all(0 <= v <= 1 for v in self.box) or x2 <= x1 or y2 <= y1:
            raise ValueError("box must be 0-1 fractions with x2 > x1 and y2 > y1")
        return self


class MaterialZoneOut(MaterialZone):
    material_name: str | None = None
    status: str | None = None
    sees: str | None = None
    status_at: datetime | None = None


class MaterialZonesPut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    zones: list[MaterialZone] = Field(max_length=20)


class ObservedCount(_In):
    label: str = Field(min_length=1, max_length=60)
    present: int = Field(ge=0)
    used: int = Field(ge=0)


class ObservedZone(_In):
    zone_key: str = ZoneKey
    sees: str = Field(max_length=60)
    status: Literal["empty", "present", "used"]
    label: str | None = Field(None, max_length=60)


class UsedEntry(_In):
    kind: Literal["items", "zone"]
    label: str = Field(min_length=1, max_length=60)
    count: int | None = Field(None, ge=1, le=10000)
    zone_key: str | None = Field(None, max_length=16)
    item_ids: list[int] = Field(default_factory=list, max_length=1000)


class MaterialObservation(_In):
    event_id: uuid.UUID
    project_id: uuid.UUID
    camera_id: str = Field(min_length=1, max_length=64)
    observed_at: AwareDatetime
    mode: Literal["accurate", "fast"]
    counts: list[ObservedCount] = Field(default_factory=list, max_length=50)
    zones: list[ObservedZone] = Field(default_factory=list, max_length=20)
    used: list[UsedEntry] = Field(default_factory=list, max_length=50)


class MaterialObservationOut(BaseModel):
    event_id: uuid.UUID
    status: Literal["accepted", "duplicate"]
    suggestions: int = 0


# ---- admin side (web app, user auth) ----------------------------------------------
class DeviceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    project_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


class DeviceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=100)
    project_ids: list[uuid.UUID] | None = Field(None, min_length=1, max_length=50)
    is_active: bool | None = None


class CameraOut(BaseModel):
    camera_id: str
    role: CameraRole
    online: bool
    fps: float
    error: str | None
    last_seen_at: datetime


class DeviceOut(BaseModel):
    id: uuid.UUID
    name: str
    key_prefix: str
    is_active: bool
    project_ids: list[uuid.UUID]
    last_seen_at: datetime | None
    online: bool
    service_version: str | None
    enrolled: int | None
    outbox_pending: int | None
    cameras: list[CameraOut]
    created_at: datetime


class DeviceCreated(BaseModel):
    device: DeviceOut
    api_key: str = Field(description="Shown once. Store it in the CV station's .env")


class EnrollmentFailureOut(BaseModel):
    worker_id: uuid.UUID
    full_name: str
    reason: str
    reported_at: datetime


class CvStatusOut(BaseModel):
    project_id: uuid.UUID
    cv_enabled: bool
    devices: int
    cameras: list[CameraOut]
    enrollment_failures: list[EnrollmentFailureOut]


class SightingOut(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    full_name: str
    camera_id: str
    seen_at: datetime
    direction: Literal["entry", "exit"] | None
    id_confidence: Decimal
    liveness: Liveness
    applied: bool
    note: str | None
