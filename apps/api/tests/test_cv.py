import io
import json
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.attendance.models import AttendanceRecord
from app.modules.integrations_cv.service import close_day
from app.modules.projects.models import Project
from tests.helpers import API, create_contractor, create_project, create_worker, signup

CV = f"{API}/integrations/cv"
TZ = ZoneInfo("Asia/Karachi")


def _jpeg(color: tuple[int, int, int] = (120, 120, 120)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (160, 120), color).save(buf, format="JPEG")
    return buf.getvalue()


def _setup(client: TestClient):  # type: ignore[no-untyped-def]
    oa = signup(client)
    p = create_project(client, oa)
    r = client.post(
        f"{API}/cv-devices",
        headers=oa.headers,
        json={"name": "Site laptop", "project_ids": [p["id"]]},
    )
    assert r.status_code == 201, r.text
    key = {"X-API-Key": r.json()["api_key"]}
    return oa, p, key, r.json()["device"]


def _assign(client: TestClient, oa, worker: dict, project_id: str) -> None:  # type: ignore[no-untyped-def]
    r = client.post(
        f"{API}/workers/{worker['id']}/assignments",
        headers=oa.headers,
        json={"project_id": project_id, "start_date": "2026-01-01"},
    )
    assert r.status_code == 201, r.text


def _at(days_ago: int, hh: int, mm: int = 0) -> datetime:
    d = datetime.now(TZ).date() - timedelta(days=days_ago)
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=TZ)


def _event(project_id: str, worker_id: str, at: datetime, **kw: object) -> dict:  # type: ignore[type-arg]
    return {
        "event_id": str(uuid.uuid4()),
        "project_id": project_id,
        "camera_id": "station-01",
        "worker_id": worker_id,
        "id_confidence": 0.71,
        "liveness": "not_checked",
        "seen_at": at.isoformat(),
    } | kw


def test_api_key_auth_and_project_scope(client: TestClient) -> None:
    oa, p, key, device = _setup(client)
    assert client.get(f"{CV}/config").status_code == 401
    assert client.get(f"{CV}/config", headers={"X-API-Key": "cvk_nope_wrong"}).status_code == 401
    cfg = client.get(f"{CV}/config", headers=key).json()
    assert cfg["projects"][0]["project_id"] == p["id"]
    s = cfg["projects"][0]["settings"]
    assert s["match_threshold"] == "0.45" and s["confirm_frames"] == 3
    other = create_project(client, oa)
    assert client.get(f"{CV}/projects/{other['id']}/workers", headers=key).status_code == 403
    # rotate → old key dead; revoke → new key dead
    rotated = client.post(f"{API}/cv-devices/{device['id']}/rotate-key", headers=oa.headers).json()
    assert client.get(f"{CV}/config", headers=key).status_code == 401
    new_key = {"X-API-Key": rotated["api_key"]}
    assert client.get(f"{CV}/config", headers=new_key).status_code == 200
    client.patch(f"{API}/cv-devices/{device['id']}", headers=oa.headers, json={"is_active": False})
    assert client.get(f"{CV}/config", headers=new_key).json()["error"]["code"] == "DEVICE_REVOKED"


def test_workers_list_and_photo(client: TestClient) -> None:
    oa, p, key, _ = _setup(client)
    w = create_worker(client, oa, biometric_consent=True)
    no_consent = create_worker(client, oa)
    for x in (w, no_consent):
        _assign(client, oa, x, p["id"])
    up = client.post(
        f"{API}/workers/{w['id']}/photo",
        headers=oa.headers,
        files={"file": ("f.jpg", _jpeg(), "image/jpeg")},
    )
    assert up.status_code == 200, up.text
    body = client.get(f"{CV}/projects/{p['id']}/workers", headers=key).json()
    rows = {r["worker_id"]: r for r in body["workers"]}
    assert rows[w["id"]]["assigned_to_project"] and rows[w["id"]]["biometric_consent"]
    assert rows[w["id"]]["photo_url"].endswith(f"/workers/{w['id']}/photo")
    assert rows[no_consent["id"]]["biometric_consent"] is False
    photo = client.get(f"{CV}/workers/{w['id']}/photo", headers=key)
    assert photo.status_code == 200 and photo.headers["content-type"].startswith("image/")
    assert client.get(f"{CV}/workers/{no_consent['id']}/photo", headers=key).status_code == 404
    later = client.get(
        f"{CV}/projects/{p['id']}/workers",
        headers=key,
        params={"updated_since": body["server_time"]},
    ).json()
    assert later["workers"] == []


def test_entry_exit_events_build_record(client: TestClient, db: Session) -> None:
    oa, p, key, _ = _setup(client)
    w = create_worker(client, oa)
    stranger = create_worker(client, oa)
    _assign(client, oa, w, p["id"])
    entry = _event(p["id"], w["id"], _at(1, 8, 2), direction="entry")
    r = client.post(f"{CV}/attendance-events", headers=key, json={"events": [entry]}).json()
    assert r["results"][0]["status"] == "accepted"
    again = client.post(f"{CV}/attendance-events", headers=key, json={"events": [entry]}).json()
    assert again["results"][0]["status"] == "duplicate"
    low = _event(p["id"], w["id"], _at(1, 12), id_confidence=0.2, direction="exit")
    out = _event(p["id"], w["id"], _at(1, 17, 30), direction="exit")
    bad = _event(p["id"], stranger["id"], _at(1, 9))
    res = client.post(
        f"{CV}/attendance-events", headers=key, json={"events": [low, out, bad]}
    ).json()["results"]
    assert [x["status"] for x in res] == ["accepted", "accepted", "rejected"]
    assert res[2]["reason"] == "worker_not_assigned"

    day = _at(1, 0).date()
    rec = db.scalar(
        select(AttendanceRecord).where(AttendanceRecord.worker_id == uuid.UUID(w["id"]))
    )
    assert rec is not None and rec.source == "cv" and rec.work_date == day
    assert rec.check_in == _at(1, 8, 2) and rec.check_out == _at(1, 17, 30)
    assert rec.flags == []
    sightings = client.get(
        f"{API}/projects/{p['id']}/attendance/{day}/sightings", headers=oa.headers
    ).json()
    assert [(s["applied"], s["note"]) for s in sightings] == [
        (True, None),
        (False, "low_confidence"),
        (True, None),
    ]
    sheet = client.get(f"{API}/projects/{p['id']}/attendance/{day}", headers=oa.headers).json()
    assert (
        sheet["rows"][0]["record"]["source"] == "cv"
        and sheet["rows"][0]["record"]["check_in"] == "08:02"
    )


def test_manual_record_wins_and_future_rejected(client: TestClient) -> None:
    oa, p, key, _ = _setup(client)
    w = create_worker(client, oa)
    _assign(client, oa, w, p["id"])
    day = _at(1, 0).date()
    client.put(
        f"{API}/projects/{p['id']}/attendance/{day}",
        headers=oa.headers,
        json={"records": [{"worker_id": w["id"], "status": "absent"}]},
    )
    client.post(
        f"{CV}/attendance-events",
        headers=key,
        json={"events": [_event(p["id"], w["id"], _at(1, 8), direction="entry")]},
    )
    sheet = client.get(f"{API}/projects/{p['id']}/attendance/{day}", headers=oa.headers).json()
    assert (
        sheet["rows"][0]["record"]["status"] == "absent"
        and sheet["rows"][0]["record"]["source"] == "manual"
    )
    s = client.get(
        f"{API}/projects/{p['id']}/attendance/{day}/sightings", headers=oa.headers
    ).json()
    assert s[0]["note"] == "manual_record_exists"
    future = _event(p["id"], w["id"], datetime.now(TZ) + timedelta(hours=2))
    assert (
        client.post(f"{CV}/attendance-events", headers=key, json={"events": [future]}).json()[
            "results"
        ][0]["reason"]
        == "invalid_timestamp"
    )


def test_close_day_statuses(client: TestClient, db: Session) -> None:
    oa, p, key, _ = _setup(client)
    full, half, entry_only, absent = (create_worker(client, oa) for _ in range(4))
    for w in (full, half, entry_only, absent):
        _assign(client, oa, w, p["id"])
    # pick a recent working day (Mon–Sat by default)
    days_ago = next(d for d in range(1, 8) if _at(d, 0).weekday() != 6)
    ev = [
        _event(p["id"], full["id"], _at(days_ago, 8), direction="entry"),
        _event(p["id"], full["id"], _at(days_ago, 18, 40), direction="exit"),
        _event(p["id"], half["id"], _at(days_ago, 8), direction="entry"),
        _event(p["id"], half["id"], _at(days_ago, 13), direction="exit"),
        _event(p["id"], entry_only["id"], _at(days_ago, 8, 30), direction="entry"),
    ]
    client.post(f"{CV}/attendance-events", headers=key, json={"events": ev})
    project = db.get(Project, uuid.UUID(p["id"]))
    assert project is not None
    day = _at(days_ago, 0).date()
    counts = close_day(db, project, day)
    assert counts == {"present": 2, "half_day": 1, "absent": 1, "flagged": 1}
    assert close_day(db, project, day) == {"skipped": 1}
    sheet = {
        r["worker_id"]: r["record"]
        for r in client.get(
            f"{API}/projects/{p['id']}/attendance/{day}", headers=oa.headers
        ).json()["rows"]
    }
    assert sheet[full["id"]]["status"] == "present" and sheet[full["id"]]["overtime_hours"] == "1.5"
    assert sheet[half["id"]]["status"] == "half_day"
    assert (
        sheet[entry_only["id"]]["status"] == "present"
        and "missing_exit" in sheet[entry_only["id"]]["flags"]
    )
    assert sheet[absent["id"]]["status"] == "absent" and sheet[absent["id"]]["source"] == "cv"


def test_safety_event_and_heartbeat(client: TestClient) -> None:
    oa, p, key, _ = _setup(client)
    c = create_contractor(client, oa)
    w = create_worker(client, oa, contractor_id=c["id"])
    meta = {
        "event_id": str(uuid.uuid4()),
        "project_id": p["id"],
        "camera_id": "site-01",
        "track_id": "site-01:17",
        "detected_at": _at(0, 0).isoformat() if datetime.now(TZ).hour else _at(1, 23).isoformat(),
        "violation_duration_seconds": 6.5,
        "violations": ["no_helmet"],
        "ppe": {"helmet": {"present": False, "confidence": 0.9}},
        "person_bbox": {"x": 10, "y": 10, "w": 50, "h": 120, "frame_w": 160, "frame_h": 120},
        "worker_id": w["id"],
        "id_confidence": 0.66,
    }
    files = {"snapshot": ("s.jpg", _jpeg((200, 40, 40)), "image/jpeg")}
    r = client.post(
        f"{CV}/safety-events", headers=key, data={"event": json.dumps(meta)}, files=files
    )
    assert r.status_code == 201, r.text
    dup = client.post(
        f"{CV}/safety-events", headers=key, data={"event": json.dumps(meta)}, files=files
    )
    assert dup.status_code == 200 and dup.json()["status"] == "duplicate"
    v = client.get(f"{API}/violations/{r.json()['violation_id']}", headers=oa.headers).json()
    assert v["source"] == "cv" and v["contractor_id"] == c["id"] and v["snapshot_thumb_url"]

    hb = {
        "sent_at": datetime.now(TZ).isoformat(),
        "service_version": "0.1.0",
        "cameras": [
            {"camera_id": "station-01", "role": "attendance", "status": "online", "fps": 2.0}
        ],
        "gallery": {"project_id": p["id"], "enrolled": 1},
        "enrollment_failures": [{"worker_id": w["id"], "reason": "no_face_detected"}],
    }
    assert client.post(f"{CV}/heartbeat", headers=key, json=hb).status_code == 204
    _assign(client, oa, w, p["id"])
    st = client.get(f"{API}/projects/{p['id']}/cv-status", headers=oa.headers).json()
    assert st["cameras"][0]["online"] is True
    assert st["enrollment_failures"][0]["reason"] == "no_face_detected"
    devices = client.get(f"{API}/cv-devices", headers=oa.headers).json()
    assert devices[0]["online"] and devices[0]["enrolled"] == 1


def test_saving_sheet_keeps_untouched_cv_rows(client: TestClient, db: Session) -> None:
    oa, p, key, _ = _setup(client)
    a, b = create_worker(client, oa), create_worker(client, oa)
    for w in (a, b):
        _assign(client, oa, w, p["id"])
    ev = [_event(p["id"], w["id"], _at(1, 8), direction="entry") for w in (a, b)]
    client.post(f"{CV}/attendance-events", headers=key, json={"events": ev})
    day = _at(1, 0).date()
    rows = client.get(f"{API}/projects/{p['id']}/attendance/{day}", headers=oa.headers).json()[
        "rows"
    ]
    payload = [
        {
            "worker_id": r["worker_id"],
            "status": "absent" if r["worker_id"] == b["id"] else r["record"]["status"],
            "check_in": r["record"]["check_in"],
            "check_out": r["record"]["check_out"],
            "overtime_hours": "0",
        }
        for r in rows
    ]
    saved = client.put(
        f"{API}/projects/{p['id']}/attendance/{day}", headers=oa.headers, json={"records": payload}
    ).json()
    src = {r["worker_id"]: r["record"]["source"] for r in saved["rows"]}
    assert src == {a["id"]: "cv", b["id"]: "manual"}
