import json
import uuid
from datetime import UTC, datetime, timedelta

import cv2
import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from station.app import create_app
from station.backend import Backend
from station.config import Settings
from station.engines import FakeEngine
from station.runtime import Station

PID = str(uuid.uuid4())
ALI, BILAL, NOFACE = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
RED, BLUE, GREEN = (40, 40, 220), (220, 40, 40), (40, 220, 40)  # BGR


def jpeg(color: tuple[int, int, int], w: int = 64, h: int = 48) -> bytes:
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:] = color
    return cv2.imencode(".jpg", img)[1].tobytes()


class FakeBackend:
    """Implements the backend CV contract in memory (httpx MockTransport)."""

    def __init__(self) -> None:
        self.events: list[dict] = []  # type: ignore[type-arg]
        self.heartbeats: list[dict] = []  # type: ignore[type-arg]
        self.uploads: list[tuple[str, dict, bool]] = []  # type: ignore[type-arg]
        self.zones: list[dict] = []  # type: ignore[type-arg]
        self.required_ppe: list[str] = []
        self.materials: list[dict] = []  # type: ignore[type-arg]
        self.down = False
        self.workers = [
            self._w(ALI, "Ali Khan"),
            self._w(BILAL, "Bilal Ahmed"),
            self._w(NOFACE, "Dark Photo"),
            self._w(str(uuid.uuid4()), "No Consent", consent=False),
        ]

    @staticmethod
    def _w(wid: str, name: str, consent: bool = True) -> dict:  # type: ignore[type-arg]
        return {
            "worker_id": wid,
            "full_name": name,
            "trade": "mason",
            "contractor_name": None,
            "status": "active",
            "assigned_to_project": True,
            "biometric_consent": consent,
            "photo_url": f"/api/v1/integrations/cv/workers/{wid}/photo",
            "photo_updated_at": "2026-11-10T10:00:00+05:00",
        }

    def handler(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("down")
        if request.headers.get("x-api-key") != "cvk_test_key":
            return httpx.Response(401, json={"error": {"code": "INVALID_API_KEY"}})
        path = request.url.path
        if path.endswith("/config"):
            settings = {
                "match_threshold": "0.9",
                "unknown_threshold": "0.5",
                "margin": "0.05",
                "confirm_frames": 2,
                "confirm_window_seconds": 5,
                "repeat_cooldown_seconds": 30,
            }
            return httpx.Response(
                200,
                json={
                    "device_id": str(uuid.uuid4()),
                    "device_name": "t",
                    "server_time": "x",
                    "projects": [
                        {
                            "project_id": PID,
                            "name": "Tower",
                            "timezone": "Asia/Karachi",
                            "required_ppe": self.required_ppe,
                            "settings": settings,
                            "materials": self.materials,
                        }
                    ],
                },
            )
        if path.endswith(f"/projects/{PID}/workers"):
            return httpx.Response(
                200, json={"server_time": "2026-11-18T08:00:00+05:00", "workers": self.workers}
            )
        if path.endswith("/photo"):
            wid = path.split("/")[-2]
            color = {ALI: RED, BILAL: BLUE}.get(wid, (0, 0, 0))
            return httpx.Response(200, content=jpeg(color), headers={"content-type": "image/jpeg"})
        if path.endswith("/heartbeat"):
            self.heartbeats.append(json.loads(request.content))
            return httpx.Response(204)
        if path.endswith("/safety-events") or path.endswith("/material-observations"):
            body = request.content
            event = json.loads(_form_field(body, request.headers["content-type"], "event"))
            self.uploads.append((path.rsplit("/", 1)[-1], event, b"snapshot" in body))
            return httpx.Response(201, json={"event_id": event["event_id"], "status": "accepted"})
        if path.endswith("/material-zones"):
            if request.method == "PUT":
                self.zones = json.loads(request.content)["zones"]
            return httpx.Response(200, json=self.zones)
        if path.endswith("/attendance-events"):
            evs = json.loads(request.content)["events"]
            self.events.extend(evs)
            return httpx.Response(
                200,
                json={"results": [{"event_id": e["event_id"], "status": "accepted"} for e in evs]},
            )
        return httpx.Response(404)


def _form_field(body: bytes, content_type: str, name: str) -> str:
    boundary = content_type.split("boundary=")[1].encode()
    for part in body.split(b"--" + boundary):
        if f'name="{name}"'.encode() in part:
            return part.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n", 1)[0].decode()
    raise AssertionError(f"no {name} field")


@pytest.fixture
def env(tmp_path):  # type: ignore[no-untyped-def]
    fake = FakeBackend()
    s = Settings(
        engine="fake",
        site_engine="fake",
        data_dir=tmp_path,
        imarah_cv_api_key="cvk_test_key",
        run_background=False,
        imarah_backend_url="http://backend/api/v1/integrations/cv",
    )
    backend = Backend(
        s.imarah_backend_url, s.imarah_cv_api_key, 5, transport=httpx.MockTransport(fake.handler)
    )
    station = Station(s, FakeEngine(), backend)
    return fake, station


T0 = datetime(2026, 11, 18, 3, 0, tzinfo=UTC)  # 08:00 Karachi


def test_sync_enrolls_eligible_workers_and_reports_failures(env) -> None:  # type: ignore[no-untyped-def]
    fake, st = env
    stats = st.sync()
    assert stats == {"enrolled": 2, "removed": 0, "failed": 1, "unchanged": 0}
    assert set(st.enrollment.worker_ids()) == {ALI, BILAL}
    assert st.failures == {NOFACE: "no_face_detected"}
    assert st.sync()["unchanged"] == 3  # nothing re-downloaded
    fake.workers[0]["assigned_to_project"] = False  # Ali moved off the project
    assert st.sync()["removed"] == 1 and ALI not in st.enrollment.worker_ids()
    st.heartbeat()
    hb = fake.heartbeats[-1]
    assert hb["gallery"]["enrolled"] == 1 and hb["enrollment_failures"] == [
        {"worker_id": NOFACE, "reason": "no_face_detected"}
    ]


def test_entry_exit_flow_sends_events_after_confirmation(env) -> None:  # type: ignore[no-untyped-def]
    fake, st = env
    st.sync()
    first = st.process(jpeg(RED), "entry", T0)
    assert (
        first["outcome"] == "matched"
        and first["action"] == "pending_confirmation"
        and not first["event_sent"]
    )
    opened = st.process(jpeg(RED), "entry", T0 + timedelta(seconds=1))
    assert (
        opened["action"] == "opened"
        and opened["worker_name"] == "Ali Khan"
        and opened["event_sent"]
    )
    repeat = st.process(jpeg(RED), "entry", T0 + timedelta(seconds=2))
    assert repeat["action"] == "ignored_repeat" and not repeat["event_sent"]
    later = T0 + timedelta(hours=9)
    st.process(jpeg(RED), "exit", later)
    closed = st.process(jpeg(RED), "exit", later + timedelta(seconds=1))
    assert closed["action"] == "closed"
    assert st.outbox.pending() == 2
    assert st.outbox.flush(st.backend) == 2 and st.outbox.pending() == 0
    assert [(e["worker_id"], e["direction"]) for e in fake.events] == [
        (ALI, "entry"),
        (ALI, "exit"),
    ]
    assert fake.events[0]["seen_at"].startswith("2026-11-18T03:00:01")


def test_unknown_no_face_and_multiple_faces_send_nothing(env) -> None:  # type: ignore[no-untyped-def]
    _, st = env
    st.sync()
    assert st.process(jpeg(GREEN), "entry", T0)["outcome"] == "unknown"
    nf = st.process(jpeg((0, 0, 0)), "entry", T0)
    assert nf["outcome"] == "no_face" and "No face" in nf["alert"]
    assert st.process(jpeg(RED, w=200, h=40), "entry", T0)["outcome"] == "multiple_faces"
    assert st.outbox.pending() == 0


def test_outbox_keeps_events_while_backend_is_down(env) -> None:  # type: ignore[no-untyped-def]
    fake, st = env
    st.sync()
    for i in range(2):
        st.process(jpeg(BLUE), "entry", T0 + timedelta(seconds=i))
    fake.down = True
    assert st.outbox.flush(st.backend) == 0 and st.outbox.pending() == 1
    fake.down = False
    with st.outbox._lock, st.outbox._conn:
        st.outbox._conn.execute("UPDATE outbox SET next_attempt_at = '2000-01-01'")
    assert st.outbox.flush(st.backend) == 1 and fake.events[0]["worker_id"] == BILAL


def test_http_api(env) -> None:  # type: ignore[no-untyped-def]
    _, st = env
    app = create_app(st.s, st)
    with TestClient(app) as c:
        assert c.get("/status").json()["ready"] is False
        assert (
            c.post(
                "/frames",
                files={"image": ("f.jpg", jpeg(RED), "image/jpeg")},
                data={"mode": "entry"},
            ).status_code
            == 503
        )
        assert c.post("/sync").json()["enrolled"] == 2
        r = c.post(
            "/frames", files={"image": ("f.jpg", jpeg(RED), "image/jpeg")}, data={"mode": "entry"}
        )
        assert r.status_code == 200 and r.json()["worker_name"] == "Ali Khan"
        assert (
            c.post(
                "/frames", files={"image": ("f.jpg", b"nope", "image/jpeg")}, data={"mode": "entry"}
            ).status_code
            == 422
        )
        pre = c.options(
            "/status",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Private-Network": "true",
            },
        )
        assert pre.headers.get("access-control-allow-private-network") == "true"


# ---- Phase 8: safety gear + materials stations ---------------------------------------------
from station.tracker import IouTracker  # noqa: E402


class ScriptedPpe:
    """Returns the next scripted list of people (Hadi's ppe_report shape)."""

    def __init__(self) -> None:
        self.people: list[dict] = []  # type: ignore[type-arg]

    def analyze(self, img):  # type: ignore[no-untyped-def]
        return {"people": [dict(p) for p in self.people], "gear": [], "counts": {}}


def person(box, missing=(), too_far=False):  # type: ignore[no-untyped-def]
    return {
        "box": box,
        "conf": 0.8,
        "helmet": "helmet" not in missing,
        "vest": "vest" not in missing,
        "too_far": too_far,
        "missing": [] if too_far else list(missing),
    }


def _ready(slot, model) -> None:  # type: ignore[no-untyped-def]
    slot.model, slot.state = model, "ready"


def test_tracker_keeps_ids_and_expires() -> None:
    tr = IouTracker(max_age_seconds=3)
    a, b = tr.update([[0, 0, 100, 200], [300, 0, 400, 200]], T0)
    a2, b2 = tr.update([[310, 5, 410, 205], [5, 0, 105, 200]], T0 + timedelta(seconds=1))
    assert (a2.id, b2.id) == (b.id, a.id)
    (c,) = tr.update([[0, 0, 100, 200]], T0 + timedelta(seconds=10))
    assert c.id not in (a.id, b.id)


def test_safety_confirms_after_5s_identifies_and_cools_down(env) -> None:  # type: ignore[no-untyped-def]
    fake, st = env
    fake.required_ppe = ["boots", "helmet", "vest"]
    st.sync()
    ppe = ScriptedPpe()
    _ready(st.ppe_slot, ppe)
    assert st.safety.required() == ["helmet", "vest"]  # boots: model can't see them
    ppe.people = [person([0, 0, 64, 48], missing=["helmet"])]
    frame = jpeg(RED)  # the person crop is "Ali" for the fake face engine
    r = st.safety.process(frame, T0)
    assert r["people"][0]["state"] == "pending" and r["people"][0]["seconds_left"] == 5.0
    assert r["people"][0]["worker_name"] == "Ali Khan"
    for sec in range(1, 5):
        assert not st.safety.process(frame, T0 + timedelta(seconds=sec))["sent"]
    r = st.safety.process(frame, T0 + timedelta(seconds=5))
    assert r["sent"][0]["violations"] == ["no_helmet"] and r["people"][0]["state"] == "violation"
    for sec in range(6, 61):  # one frame a second; cooldown 10 min
        assert not st.safety.process(frame, T0 + timedelta(seconds=sec))["sent"]
    ppe.people = [person([0, 0, 64, 48], missing=["helmet", "vest"])]
    for sec in range(61, 66):
        assert not st.safety.process(frame, T0 + timedelta(seconds=sec))["sent"]
    r = st.safety.process(frame, T0 + timedelta(seconds=66))
    assert r["sent"][0]["violations"] == ["no_vest"]  # helmet still cooling down
    assert st.uploads.pending("safety") == 2
    assert st.uploads.flush(st.backend) == 2
    kind, ev, has_snap = fake.uploads[0]
    assert kind == "safety-events" and has_snap
    assert ev["worker_id"] == ALI and ev["violations"] == ["no_helmet"]
    assert (
        ev["track_id"].startswith("station-01-safety:") and ev["violation_duration_seconds"] == 5.0
    )
    assert set(ev["ppe"]) == {"helmet", "vest"} and ev["ppe"]["helmet"]["present"] is False


def test_safety_gap_resets_timer_and_too_far_never_judged(env) -> None:  # type: ignore[no-untyped-def]
    fake, st = env
    fake.required_ppe = ["helmet"]
    st.sync()
    ppe = ScriptedPpe()
    _ready(st.ppe_slot, ppe)
    frame = jpeg(GREEN)  # unknown face → anonymous
    ppe.people = [person([0, 0, 64, 48], missing=["helmet"])]
    st.safety.process(frame, T0)
    ppe.people = [person([0, 0, 64, 48])]  # helmet back on
    st.safety.process(frame, T0 + timedelta(seconds=3))
    ppe.people = [person([0, 0, 64, 48], missing=["helmet"])]
    for sec in range(4, 9):  # timer restarted at 4 s
        assert not st.safety.process(frame, T0 + timedelta(seconds=sec))["sent"]
    assert st.safety.process(frame, T0 + timedelta(seconds=9))["sent"][0]["worker_name"] is None
    ppe.people = [person([0, 0, 10, 12], too_far=True)]
    for i in range(10):
        r = st.safety.process(frame, T0 + timedelta(seconds=20 + i))
    assert r["people"][0]["state"] == "too_far" and st.uploads.pending("safety") == 1


class ScriptedMaterials:
    owl_loaded = True

    def __init__(self) -> None:
        self.items: list[dict] = []  # type: ignore[type-arg]
        self.zones: list[dict] = []  # type: ignore[type-arg]
        self.calls: list[tuple] = []  # type: ignore[type-arg]

    def analyze(self, img, state, zones=(), names=None, confirm=3, accurate=True):  # type: ignore[no-untyped-def]
        self.calls.append((list(zones), list(names or []), confirm, accurate))
        state["items"] = [{"id": i["id"]} for i in self.items]  # something to persist
        by: dict = {}  # type: ignore[type-arg]
        for it in self.items:
            by.setdefault(it["label"], {"present": 0, "used": 0})[it["status"]] += 1
        return {
            "items": [dict(i) for i in self.items],
            "zones": [dict(z) for z in self.zones],
            "counts": {"by_material": by},
        }


def test_materials_reports_used_items_and_emptied_pile_once(env) -> None:  # type: ignore[no-untyped-def]
    fake, st = env
    cement = {
        "material_id": str(uuid.uuid4()),
        "name": "OPC Cement",
        "unit": "bag",
        "cv_label": "cement bags",
        "units_per_item": "1.000",
    }
    sand = {
        "material_id": str(uuid.uuid4()),
        "name": "Ravi Sand",
        "unit": "cft",
        "cv_label": None,
        "units_per_item": "1.000",
    }
    fake.materials = [cement, sand]
    st.sync()
    st.materials.save_zones(
        [
            {
                "zone_key": "Z1",
                "name": "Cement store",
                "box": [0, 0, 0.5, 1],
                "material_id": cement["material_id"],
            },
            {
                "zone_key": "Z2",
                "name": "Sand bay",
                "box": [0.5, 0, 1, 1],
                "material_id": sand["material_id"],
            },
        ]
    )
    model = ScriptedMaterials()
    _ready(st.materials_slot, model)
    bag = {
        "id": 1,
        "label": "cement bags",
        "box": [2, 2, 20, 20],
        "status": "present",
        "outside_zone": False,
    }
    model.items = [bag]
    model.zones = [
        {
            "id": "Z2",
            "sees": "ravi sand",
            "confidence": 0.9,
            "status": "present",
            "material": "ravi sand",
        }
    ]
    r = st.materials.process(jpeg(GREEN), True, T0)
    assert model.calls[0][1] == ["cement bags", "ravi sand"] and model.calls[0][2] == 2
    assert r["used"] == [] and r["reported"] is True and r["zones"][0]["name"] == "Sand bay"
    # unchanged frame within 5 min: nothing sent
    assert st.materials.process(jpeg(GREEN), True, T0 + timedelta(seconds=10))["reported"] is False
    model.items = [bag | {"status": "used"}]
    model.zones = [
        {"id": "Z2", "sees": "empty", "confidence": 0.9, "status": "used", "material": "ravi sand"}
    ]
    r = st.materials.process(jpeg(GREEN), False, T0 + timedelta(seconds=20))
    assert r["mode"] == "fast" and model.calls[-1][2:] == (3, False)
    assert r["used"] == [
        {"kind": "items", "label": "cement bags", "count": 1, "zone_key": "Z1", "item_ids": [1]},
        {"kind": "zone", "label": "ravi sand", "zone_key": "Z2"},
    ]
    # restart: state comes back from SQLite, the same used bag is not reported again
    from station.materials import MaterialsMonitor

    st.materials = MaterialsMonitor(st)
    r = st.materials.process(jpeg(GREEN), True, T0 + timedelta(seconds=30))
    assert r["used"] == []
    assert st.uploads.flush(st.backend) == 2
    kinds = [(k, len(e["used"]), snap) for k, e, snap in fake.uploads]
    assert kinds == [("material-observations", 0, True), ("material-observations", 2, True)]


def test_site_endpoints_and_heartbeat_cameras(env) -> None:  # type: ignore[no-untyped-def]
    fake, st = env
    st.sync()
    app = create_app(st.s, st)
    with TestClient(app) as c:
        assert c.post(
            "/safety/frames", files={"image": ("f.jpg", jpeg(RED), "image/jpeg")}
        ).status_code in (200, 503)
        c.post("/safety/start")
        for _ in range(50):
            if st.ppe_slot.state == "ready":
                break
            import time

            time.sleep(0.02)
        r = c.post("/safety/frames", files={"image": ("f.jpg", jpeg(RED), "image/jpeg")})
        assert r.status_code == 200 and r.json()["people"] == []
        assert c.get("/status").json()["safety"]["state"] == "ready"
        assert c.put("/materials/zones", json={"zones": []}).status_code == 200
    st.heartbeat()
    roles = {cam["role"] for cam in fake.heartbeats[-1]["cameras"]}
    assert roles == {"attendance", "safety"}  # materials page never opened
