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
                            "required_ppe": [],
                            "settings": settings,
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
        if path.endswith("/attendance-events"):
            evs = json.loads(request.content)["events"]
            self.events.extend(evs)
            return httpx.Response(
                200,
                json={"results": [{"event_id": e["event_id"], "status": "accepted"} for e in evs]},
            )
        return httpx.Response(404)


@pytest.fixture
def env(tmp_path):  # type: ignore[no-untyped-def]
    fake = FakeBackend()
    s = Settings(
        engine="fake",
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
