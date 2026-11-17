"""Mock of the Module 2 CV integration API (docs/cv-spec-for-ayaan.md §6).

Lets the CV service be developed before the real backend endpoints exist.
Validates every request against the same Pydantic contract the real API uses,
keeps received events in memory, and logs them.

Run (from apps/api):
    .venv/bin/python -m scripts.mock_cv_backend            # http://localhost:8100
    MOCK_CV_PORT=8200 .venv/bin/python -m scripts.mock_cv_backend

CV service config:
    IMARAH_BACKEND_URL=http://localhost:8100/api/v1/integrations/cv
    IMARAH_CV_API_KEY=cvk_mock_devkey123

Debug:
    GET  /mock/events   -> everything received
    POST /mock/reset    -> clear received events
"""

import json
import logging
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import ValidationError

from app.modules.integrations_cv.schemas import (
    MAX_SNAPSHOT_BYTES,
    AttendanceEventsIn,
    AttendanceEventsOut,
    CvConfigOut,
    CvProjectConfig,
    CvProjectSettings,
    CvWorker,
    CvWorkersOut,
    EventResult,
    HeartbeatIn,
    SafetyEvent,
    SafetyEventOut,
)

log = logging.getLogger("mock_cv")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURES = Path(os.environ.get("MOCK_CV_FIXTURES", REPO_ROOT / "docs" / "cv-fixtures"))
API_KEY = os.environ.get("MOCK_CV_API_KEY", "cvk_mock_devkey123")
PREFIX = "/api/v1/integrations/cv"

_fixture = json.loads((FIXTURES / "workers.json").read_text())
PROJECT_ID = uuid.UUID(_fixture["project"]["project_id"])
DEVICE_ID = uuid.UUID(_fixture["device"]["device_id"])

received: dict[str, list[dict[str, Any]]] = {"heartbeats": [], "attendance": [], "safety": []}
seen_event_ids: set[uuid.UUID] = set()

app = FastAPI(title="Imarah CV mock backend", version="1.0")


def _err(status: int, code: str, message: str, details: dict | None = None) -> JSONResponse:  # type: ignore[type-arg]
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "details": details or {}}},
    )


@app.exception_handler(RequestValidationError)
async def _validation(_: Any, exc: RequestValidationError) -> JSONResponse:
    log.warning("422 validation error: %s", exc.errors())
    return _err(422, "VALIDATION_ERROR", "Request validation failed", {"errors": exc.errors()})


@app.exception_handler(HTTPException)
async def _http(_: Any, exc: HTTPException) -> JSONResponse:
    code = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 413: "PAYLOAD_TOO_LARGE"}
    return _err(exc.status_code, code.get(exc.status_code, "HTTP_ERROR"), str(exc.detail))


def require_key(x_api_key: str | None = Header(None)) -> None:
    if x_api_key != API_KEY:
        raise HTTPException(401, "Missing or invalid X-API-Key")


def _check_project(project_id: uuid.UUID) -> None:
    if project_id != PROJECT_ID:
        raise HTTPException(403, "Project not allowed for this API key")


def _workers() -> list[dict[str, Any]]:
    return list(_fixture["workers"])


@app.get(f"{PREFIX}/config", response_model=CvConfigOut, dependencies=[Depends(require_key)])
def config() -> CvConfigOut:
    p = _fixture["project"]
    return CvConfigOut(
        device_id=DEVICE_ID,
        device_name=_fixture["device"]["name"],
        server_time=datetime.now(UTC),
        projects=[
            CvProjectConfig(
                project_id=PROJECT_ID,
                name=p["name"],
                timezone=p["timezone"],
                required_ppe=p["required_ppe"],
                settings=CvProjectSettings(**p["settings"]),
            )
        ],
    )


@app.post(f"{PREFIX}/heartbeat", status_code=204, dependencies=[Depends(require_key)])
def heartbeat(body: HeartbeatIn) -> Response:
    received["heartbeats"].append(body.model_dump(mode="json"))
    log.info(
        "heartbeat cameras=%s failures=%d",
        [c.camera_id for c in body.cameras],
        len(body.enrollment_failures),
    )
    return Response(status_code=204)


@app.get(
    f"{PREFIX}/projects/{{project_id}}/workers",
    response_model=CvWorkersOut,
    dependencies=[Depends(require_key)],
)
def workers(project_id: uuid.UUID, updated_since: datetime | None = Query(None)) -> CvWorkersOut:
    _check_project(project_id)
    items = []
    for w in _workers():
        changed = datetime.fromisoformat(w["updated_at"])
        if updated_since and changed <= updated_since:
            continue
        has_photo = (FIXTURES / "photos" / f"{w['worker_id']}.jpg").exists()
        items.append(
            CvWorker(
                worker_id=w["worker_id"],
                full_name=w["full_name"],
                trade=w.get("trade"),
                contractor_name=w.get("contractor_name"),
                status=w["status"],
                assigned_to_project=w["assigned_to_project"],
                biometric_consent=w["biometric_consent"],
                photo_url=f"{PREFIX}/workers/{w['worker_id']}/photo" if has_photo else None,
                photo_updated_at=w.get("photo_updated_at") if has_photo else None,
            )
        )
    return CvWorkersOut(server_time=datetime.now(UTC), workers=items)


@app.get(f"{PREFIX}/workers/{{worker_id}}/photo", dependencies=[Depends(require_key)])
def photo(worker_id: uuid.UUID) -> FileResponse:
    path = FIXTURES / "photos" / f"{worker_id}.jpg"
    if not path.exists():
        raise HTTPException(404, "No photo for this worker")
    return FileResponse(path, media_type="image/jpeg")


@app.post(
    f"{PREFIX}/attendance-events",
    response_model=AttendanceEventsOut,
    dependencies=[Depends(require_key)],
)
def attendance_events(body: AttendanceEventsIn) -> AttendanceEventsOut:
    known = {uuid.UUID(w["worker_id"]): w for w in _workers()}
    results = []
    for ev in body.events:
        if ev.event_id in seen_event_ids:
            results.append(EventResult(event_id=ev.event_id, status="duplicate"))
            continue
        if ev.project_id != PROJECT_ID:
            results.append(
                EventResult(event_id=ev.event_id, status="rejected", reason="project_not_allowed")
            )
            continue
        w = known.get(ev.worker_id)
        if w is None:
            results.append(
                EventResult(event_id=ev.event_id, status="rejected", reason="worker_not_found")
            )
            continue
        if not w["assigned_to_project"]:
            results.append(
                EventResult(event_id=ev.event_id, status="rejected", reason="worker_not_assigned")
            )
            continue
        seen_event_ids.add(ev.event_id)
        received["attendance"].append(ev.model_dump(mode="json"))
        log.info(
            "attendance %s %s conf=%.2f liveness=%s",
            w["full_name"],
            ev.seen_at,
            ev.id_confidence,
            ev.liveness,
        )
        results.append(EventResult(event_id=ev.event_id, status="accepted"))
    return AttendanceEventsOut(results=results)


@app.post(f"{PREFIX}/safety-events", dependencies=[Depends(require_key)])
async def safety_events(
    event: str = Form(...),
    snapshot: UploadFile = File(...),
    face_crop: UploadFile | None = File(None),
) -> JSONResponse:
    try:
        ev = SafetyEvent.model_validate_json(event)
    except ValidationError as exc:
        return _err(422, "VALIDATION_ERROR", "Invalid event part", {"errors": exc.errors()})
    _check_project(ev.project_id)
    snap = await snapshot.read()
    if len(snap) > MAX_SNAPSHOT_BYTES:
        raise HTTPException(413, "Snapshot exceeds 1 MB")
    if not snap.startswith(b"\xff\xd8"):
        return _err(422, "VALIDATION_ERROR", "snapshot must be a JPEG")
    if ev.event_id in seen_event_ids:
        return JSONResponse(
            status_code=200,
            content=SafetyEventOut(event_id=ev.event_id, status="duplicate").model_dump(
                mode="json"
            ),
        )
    seen_event_ids.add(ev.event_id)
    record = ev.model_dump(mode="json") | {
        "snapshot_bytes": len(snap),
        "face_crop_bytes": len(await face_crop.read()) if face_crop else 0,
    }
    received["safety"].append(record)
    log.info(
        "safety %s worker=%s track=%s", ev.violations, ev.worker_id or "anonymous", ev.track_id
    )
    out = SafetyEventOut(event_id=ev.event_id, status="accepted", violation_id=uuid.uuid4())
    return JSONResponse(status_code=201, content=out.model_dump(mode="json"))


@app.get("/mock/events")
def mock_events() -> dict[str, Any]:
    return {k: v[-200:] for k, v in received.items()}


@app.post("/mock/reset", status_code=204)
def mock_reset() -> Response:
    for v in received.values():
        v.clear()
    seen_event_ids.clear()
    return Response(status_code=204)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("MOCK_CV_PORT", "8100")))
