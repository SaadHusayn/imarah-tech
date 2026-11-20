import hmac
import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import Unauthorized
from app.core.ratelimit import client_ip, limiter
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user
from app.modules.integrations_cv import materials_cam, service
from app.modules.integrations_cv.models import CvDevice
from app.modules.integrations_cv.schemas import (
    AttendanceEventsIn,
    AttendanceEventsOut,
    CvConfigOut,
    CvStatusOut,
    CvWorkersOut,
    DeviceCreate,
    DeviceCreated,
    DeviceOut,
    DeviceUpdate,
    HeartbeatIn,
    MaterialObservationOut,
    MaterialZoneOut,
    MaterialZonesPut,
    SafetyEventOut,
    SightingOut,
)

Db = Depends(get_db)
Store = Depends(get_storage)


def current_device(
    request: Request, x_api_key: str | None = Header(None), db: Session = Db
) -> CvDevice:
    # Failed keys are limited per address; a valid device per key (NFR-04).
    try:
        device = service.authenticate(db, x_api_key)
    except Unauthorized:
        limiter.check(f"cv-auth-fail:ip:{client_ip(request)}", 30, 300)
        raise
    limiter.check(f"cv:device:{device.id}", 600, 60)
    return device


Device = Depends(current_device)

# ---- CV contract v1 (X-API-Key) ---------------------------------------------------------
cv_router = APIRouter(prefix="/integrations/cv", tags=["cv-integration"])


@cv_router.get("/config", response_model=CvConfigOut)
def cv_config(device: CvDevice = Device, db: Session = Db) -> CvConfigOut:
    return service.config(db, device)


@cv_router.post("/heartbeat", status_code=204)
def cv_heartbeat(data: HeartbeatIn, device: CvDevice = Device, db: Session = Db) -> Response:
    service.heartbeat(db, device, data)
    return Response(status_code=204)


@cv_router.get("/projects/{project_id}/workers", response_model=CvWorkersOut)
def cv_workers(
    project_id: uuid.UUID,
    updated_since: datetime | None = Query(None),
    device: CvDevice = Device,
    db: Session = Db,
) -> CvWorkersOut:
    return service.workers(db, device, project_id, updated_since)


@cv_router.get("/workers/{worker_id}/photo")
def cv_worker_photo(
    worker_id: uuid.UUID, device: CvDevice = Device, db: Session = Db, storage: Storage = Store
) -> Response:
    data, mime = service.worker_photo(db, storage, device, worker_id)
    return Response(content=data, media_type=mime, headers={"Cache-Control": "no-store"})


@cv_router.post("/attendance-events", response_model=AttendanceEventsOut)
def cv_attendance_events(
    data: AttendanceEventsIn, device: CvDevice = Device, db: Session = Db
) -> AttendanceEventsOut:
    return service.attendance_events(db, device, data)


@cv_router.post("/safety-events", response_model=SafetyEventOut, status_code=201)
def cv_safety_event(
    event: str = Form(...),
    snapshot: UploadFile = File(...),
    face_crop: UploadFile | None = File(None),
    device: CvDevice = Device,
    db: Session = Db,
    storage: Storage = Store,
) -> JSONResponse:
    out, created = service.safety_event(db, storage, device, event, snapshot, face_crop)
    return JSONResponse(out.model_dump(mode="json"), status_code=201 if created else 200)


@cv_router.get("/projects/{project_id}/material-zones", response_model=list[MaterialZoneOut])
def cv_material_zones(
    project_id: uuid.UUID,
    camera_id: str = Query(min_length=1, max_length=64),
    device: CvDevice = Device,
    db: Session = Db,
) -> list[MaterialZoneOut]:
    return materials_cam.get_zones(db, device, project_id, camera_id)


@cv_router.put("/projects/{project_id}/material-zones", response_model=list[MaterialZoneOut])
def cv_put_material_zones(
    project_id: uuid.UUID,
    data: MaterialZonesPut,
    camera_id: str = Query(min_length=1, max_length=64),
    device: CvDevice = Device,
    db: Session = Db,
) -> list[MaterialZoneOut]:
    return materials_cam.put_zones(db, device, project_id, camera_id, data)


@cv_router.post("/material-observations", response_model=MaterialObservationOut, status_code=201)
def cv_material_observation(
    event: str = Form(...),
    snapshot: UploadFile | None = File(None),
    device: CvDevice = Device,
    db: Session = Db,
    storage: Storage = Store,
) -> JSONResponse:
    out, created = materials_cam.observation(db, storage, device, event, snapshot)
    return JSONResponse(out.model_dump(mode="json"), status_code=201 if created else 200)


# ---- admin (web app) ----------------------------------------------------------------------
admin_router = APIRouter(tags=["cv-devices"])
User = Depends(require_org_user)


@admin_router.get("/cv-devices", response_model=list[DeviceOut])
def list_devices(user: CurrentUser = User, db: Session = Db) -> list[DeviceOut]:
    return service.list_devices(db, user)


@admin_router.post("/cv-devices", response_model=DeviceCreated, status_code=201)
def create_device(data: DeviceCreate, user: CurrentUser = User, db: Session = Db) -> DeviceCreated:
    return service.create_device(db, user, data)


@admin_router.patch("/cv-devices/{device_id}", response_model=DeviceOut)
def update_device(
    device_id: uuid.UUID, data: DeviceUpdate, user: CurrentUser = User, db: Session = Db
) -> DeviceOut:
    return service.update_device(db, user, device_id, data)


@admin_router.post("/cv-devices/{device_id}/rotate-key", response_model=DeviceCreated)
def rotate_key(device_id: uuid.UUID, user: CurrentUser = User, db: Session = Db) -> DeviceCreated:
    return service.rotate_key(db, user, device_id)


@admin_router.get("/projects/{project_id}/cv-status", response_model=CvStatusOut)
def cv_status(project_id: uuid.UUID, user: CurrentUser = User, db: Session = Db) -> CvStatusOut:
    return service.project_status(db, user, project_id)


@admin_router.get(
    "/projects/{project_id}/attendance/{day}/sightings", response_model=list[SightingOut]
)
def sightings(
    project_id: uuid.UUID,
    day: date,
    worker_id: uuid.UUID | None = Query(None),
    user: CurrentUser = User,
    db: Session = Db,
) -> list[SightingOut]:
    return service.list_sightings(db, user, project_id, day, worker_id)


# ---- internal jobs (cron / manual) -----------------------------------------------------------
jobs_router = APIRouter(prefix="/internal/jobs", tags=["internal"], include_in_schema=False)


@jobs_router.post("/attendance-close-day/run")
def run_close_day(x_job_token: str | None = Header(None), db: Session = Db) -> dict[str, int]:
    secret = get_settings().internal_jobs_secret
    if not x_job_token or not hmac.compare_digest(x_job_token, secret):
        raise Unauthorized("Invalid job token")
    return {"closed": service.close_pending_days(db)}
