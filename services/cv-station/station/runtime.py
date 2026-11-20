"""Station runtime: gallery sync from the backend into Ayaan's enrollment store, frame
processing through Ayaan's FaceAttendanceService, and turning his session actions into
backend attendance events."""

import logging
import threading
import uuid
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import cv2
import numpy as np

from station import __version__
from station.backend import AuthError, Backend
from station.config import Settings
from station.outbox import Outbox
from station.site_models import build_slots
from station.uploads import UploadQueue
from station.vendor import (
    AttendanceStore,
    EnrollmentStore,
    FaceAttendanceService,
    attendance,
    recognition,
    service,
    start_of_local_day_utc,
)

log = logging.getLogger("station")

# Ayaan's actions -> backend direction. Anything else is not sent.
_SEND = {
    attendance.ACTION_OPENED: "entry",
    attendance.ACTION_CLOSED: "exit",
    attendance.ACTION_NO_OPEN_SESSION: "exit",  # exit without a check-in: backend flags it
}
_FAILURE = {service.NO_FACE: "no_face_detected", service.MULTIPLE_FACES: "multiple_faces"}


@dataclass
class Member:
    worker_id: str
    full_name: str
    trade: str | None
    contractor_name: str | None
    photo_updated_at: str | None
    enrolled: bool = False


@dataclass
class StationState:
    project_id: str | None = None
    project_name: str | None = None
    timezone: str = "Asia/Karachi"
    settings: dict[str, Any] = field(default_factory=dict)
    last_sync: str | None = None
    backend_ok: bool = False
    auth_error: bool = False
    error: str | None = None


class Station:
    def __init__(self, s: Settings, engine: Any, backend: Backend):
        s.data_dir.mkdir(parents=True, exist_ok=True)
        self.s = s
        self.engine = engine
        self.model = getattr(engine, "model_name", s.engine)
        self.backend = backend
        self.enrollment = EnrollmentStore(s.data_dir / "templates.db")
        self.attendance = AttendanceStore(s.data_dir / "sessions.db", cooldown_seconds=30)
        self.outbox = Outbox(s.data_dir / "outbox.db")
        self.uploads = UploadQueue(s.data_dir / "uploads.db")
        self.ppe_slot, self.materials_slot = build_slots(s.site_engine)
        self.project_cfg: dict[str, Any] = {}
        self.state = StationState()
        self.members: dict[str, Member] = {}
        self.failures: dict[str, str] = {}
        self.recent: deque[dict[str, Any]] = deque(maxlen=20)
        self.fps_window: deque[datetime] = deque(maxlen=50)
        self._service: FaceAttendanceService | None = None
        self._lock = threading.Lock()  # one frame / enrollment at a time (CPU-bound model)
        self._stop = threading.Event()
        self._first_sync = threading.Event()
        self._threads: list[threading.Thread] = []
        from station.materials import MaterialsMonitor
        from station.safety import SafetyMonitor

        self.safety = SafetyMonitor(self)
        self.materials = MaterialsMonitor(self)

    # ---- configuration -------------------------------------------------------------
    def _build_service(self, cfg: dict[str, Any]) -> None:
        st = cfg["settings"]
        cooldown = float(st.get("repeat_cooldown_seconds", 30))
        if self.attendance._cooldown != timedelta(seconds=cooldown):
            self.attendance = AttendanceStore(self.s.data_dir / "sessions.db", cooldown)
        self._service = FaceAttendanceService(
            self.engine,
            self.model,
            self.enrollment,
            self.attendance,
            match_threshold=float(st["match_threshold"]),
            unknown_threshold=float(st.get("unknown_threshold", 0.25)),
            margin=float(st.get("margin", 0.10)),
            confirm_frames=int(st.get("confirm_frames", 3)),
            confirm_window_seconds=float(st.get("confirm_window_seconds", 5)),
        )

    def load_config(self) -> None:
        cfg = self.backend.config()
        projects = cfg["projects"]
        if not projects:
            raise RuntimeError("This CV device has no projects assigned in the web app")
        wanted = self.s.station_project_id
        project = (
            next((p for p in projects if p["project_id"] == wanted), None)
            if wanted
            else projects[0]
        )
        if project is None:
            raise RuntimeError(f"STATION_PROJECT_ID {wanted} is not assigned to this device")
        if self.state.project_id and self.state.project_id != project["project_id"]:
            # Gallery is per project (spec §4.1 #6): start fresh on a project switch.
            for wid in self.enrollment.worker_ids():
                self.enrollment.delete_worker(wid)
            self.members.clear()
        with self._lock:
            if project["settings"] != self.state.settings or self._service is None:
                self._build_service(project)
        self.project_cfg = project
        self.state.project_id = project["project_id"]
        self.state.project_name = project["name"]
        self.state.timezone = project["timezone"]
        self.state.settings = project["settings"]

    # ---- gallery sync (spec §4.1) ------------------------------------------------------
    def sync(self) -> dict[str, int]:
        self.load_config()
        assert self.state.project_id
        body = self.backend.workers(self.state.project_id)
        stats = {"enrolled": 0, "removed": 0, "failed": 0, "unchanged": 0}
        seen: set[str] = set()
        for w in body["workers"]:
            wid = w["worker_id"]
            seen.add(wid)
            eligible = (
                w["status"] == "active"
                and w["assigned_to_project"]
                and w["biometric_consent"]
                and w["photo_url"]
            )
            if not eligible:
                if self.enrollment.count(wid):
                    self.enrollment.delete_worker(wid)
                    stats["removed"] += 1
                self.members.pop(wid, None)
                self.failures.pop(wid, None)
                continue
            old = self.members.get(wid)
            member = Member(
                wid, w["full_name"], w.get("trade"), w.get("contractor_name"), w["photo_updated_at"]
            )
            if (
                old
                and old.photo_updated_at == member.photo_updated_at
                and (old.enrolled or wid in self.failures)
            ):
                member.enrolled = old.enrolled
                self.members[wid] = member
                stats["unchanged"] += 1
                continue
            self.members[wid] = member
            self.failures.pop(wid, None)
            try:
                img = _decode(self.backend.photo(w["photo_url"]))
            except AuthError:
                raise
            except Exception:
                self.failures[wid] = "photo_download_failed"
                stats["failed"] += 1
                continue
            with self._lock:
                assert self._service is not None
                self.enrollment.delete_worker(wid)
                res = self._service.enroll(wid, img)
            member.enrolled = res.ok
            if res.ok:
                stats["enrolled"] += 1
            else:
                self.failures[wid] = _FAILURE.get(res.reason or "", "low_quality")
                stats["failed"] += 1
        for wid in set(self.enrollment.worker_ids()) - seen:  # no longer on the project at all
            self.enrollment.delete_worker(wid)
            self.members.pop(wid, None)
            stats["removed"] += 1
        self.state.last_sync = body["server_time"]
        self.state.backend_ok, self.state.auth_error, self.state.error = True, False, None
        log.info("gallery sync: %s", stats)
        return stats

    # ---- frames ------------------------------------------------------------------------
    def process(self, image_bytes: bytes, mode: str, now: datetime | None = None) -> dict[str, Any]:
        if self._service is None:
            raise RuntimeError(
                "Station is not configured yet (no successful sync with the backend)"
            )
        img = _decode(image_bytes)
        now = now or datetime.now(UTC)
        tz = ZoneInfo(self.state.timezone)
        with self._lock:
            # Ayaan's day-end rule: sessions left open before local midnight become INCOMPLETE
            offset = (tz.utcoffset(now.replace(tzinfo=None)) or timedelta()).total_seconds() / 3600
            self.attendance.mark_incomplete_before(start_of_local_day_utc(now, offset))
            res = self._service.process(img, mode, now)
        self.fps_window.append(now)
        out = {
            "outcome": res.outcome,
            "worker_id": res.worker_id,
            "worker_name": self.members[res.worker_id].full_name
            if res.worker_id in self.members
            else None,
            "score": round(res.score, 3) if res.score is not None else None,
            "action": res.attendance_action,
            "streak": res.streak,
            "needed": int(self.state.settings.get("confirm_frames", 3)),
            "alert": res.alert,
            "mode": mode,
            "at": now.isoformat(),
            "event_sent": False,
        }
        direction = _SEND.get(res.attendance_action or "")
        if res.outcome == recognition.MATCHED and direction and res.worker_id:
            event = {
                "event_id": str(uuid.uuid4()),
                "project_id": self.state.project_id,
                "camera_id": self.s.camera_id,
                "worker_id": res.worker_id,
                "id_confidence": max(0.0, min(1.0, float(res.score or 0))),
                "liveness": "not_checked",
                "seen_at": now.isoformat(),
                "direction": direction,
            }
            self.outbox.add(event)
            out["event_sent"] = True
            self.recent.appendleft(
                {
                    "worker_name": out["worker_name"],
                    "action": res.attendance_action,
                    "mode": mode,
                    "at": out["at"],
                }
            )
        return out

    # ---- reporting -----------------------------------------------------------------------
    def fps(self) -> float:
        now = datetime.now(UTC)
        recent = [t for t in self.fps_window if now - t <= timedelta(seconds=10)]
        return round(len(recent) / 10, 2)

    def cameras(self) -> list[dict[str, Any]]:
        now = datetime.now(UTC)
        cams = [
            {
                "camera_id": self.s.camera_id,
                "role": "attendance",
                "status": "online" if self.fps() > 0 else "offline",
                "fps": self.fps(),
            }
        ]
        for role, slot, mon in (
            ("safety", self.ppe_slot, self.safety),
            ("materials", self.materials_slot, self.materials),
        ):
            if slot.state == "idle":
                continue  # page never opened: not a camera of this station
            fps = mon.fps(now)
            cams.append(
                {
                    "camera_id": mon.camera_id,
                    "role": role,
                    "status": "online" if fps > 0 else "offline",
                    "fps": fps,
                    "error": slot.error[:500] if slot.error else None,
                }
            )
        return cams

    def heartbeat(self) -> None:
        payload = {
            "sent_at": datetime.now(UTC).isoformat(),
            "service_version": f"station-{__version__}/{self.model}",
            "cameras": self.cameras(),
            "gallery": {
                "project_id": self.state.project_id,
                "enrolled": len(self.enrollment.worker_ids()),
                "last_sync": self.state.last_sync,
            }
            if self.state.project_id
            else None,
            "enrollment_failures": [
                {"worker_id": w, "reason": r} for w, r in self.failures.items()
            ],
            "outbox_pending": self.outbox.pending() + self.uploads.pending(),
        }
        self.backend.heartbeat(payload)

    def status(self) -> dict[str, Any]:
        return {
            "ready": self._service is not None,
            "engine": self.s.engine,
            "model": self.model,
            "camera_id": self.s.camera_id,
            **asdict(self.state),
            "enrolled": len(self.enrollment.worker_ids()),
            "members": len(self.members),
            "failures": [
                {
                    "worker_id": w,
                    "full_name": self.members[w].full_name if w in self.members else None,
                    "reason": r,
                }
                for w, r in self.failures.items()
            ],
            "outbox_pending": self.outbox.pending(),
            "recent": list(self.recent),
            "fps": self.fps(),
            "required_ppe": self.safety.required(),
            "materials": self.materials.materials(),
            "safety": {
                **self.ppe_slot.status(),
                "camera_id": self.safety.camera_id,
                "pending_uploads": self.uploads.pending("safety"),
                "recent": list(self.safety.recent),
            },
            "materials_station": {
                **self.materials_slot.status(),
                "camera_id": self.materials.camera_id,
                "pending_uploads": self.uploads.pending("materials"),
                "recent": list(self.materials.recent),
                "last_seconds": self.materials.last_seconds,
            },
        }

    # ---- background loops ------------------------------------------------------------------
    def _guard(self, what: str, fn: Any) -> None:
        try:
            fn()
            self.state.backend_ok = True
        except AuthError:
            self.state.auth_error, self.state.backend_ok = True, False
            self.state.error = (
                "Backend rejected the API key (revoked or wrong). Update IMARAH_CV_API_KEY."
            )
            log.error("%s: API key rejected", what)
        except Exception as exc:
            self.state.backend_ok = False
            self.state.error = f"{what} failed: {exc.__class__.__name__}: {exc}"
            log.warning("%s failed: %s", what, exc)

    def _loop(self, every: float, what: str, fn: Any, after: threading.Event | None = None) -> None:
        if after is not None:
            after.wait(timeout=60)  # first heartbeat reports the synced gallery
        while not self._stop.is_set():
            self._guard(what, fn)
            if what == "gallery sync":
                self._first_sync.set()
            self._stop.wait(every)

    def sync_and_report(self) -> None:
        self._guard("gallery sync", self.sync)
        self._guard("heartbeat", self.heartbeat)

    def start(self) -> None:
        def sender() -> None:
            while not self._stop.is_set():
                sent = 0
                try:
                    sent = self.outbox.flush(self.backend)
                    sent += self.uploads.flush(self.backend)
                    self.outbox.purge_old()
                    self.uploads.purge_old()
                except AuthError:
                    self.state.auth_error = True
                except Exception as exc:
                    log.warning("outbox flush failed: %s", exc)
                self._stop.wait(0.2 if sent else 2.0)

        for target, args in (
            (self._loop, (self.s.sync_interval_seconds, "gallery sync", self.sync)),
            (
                self._loop,
                (self.s.heartbeat_interval_seconds, "heartbeat", self.heartbeat, self._first_sync),
            ),
            (sender, ()),
        ):
            t = threading.Thread(target=target, args=args, daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self) -> None:
        self._stop.set()


def _decode(data: bytes) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("not an image")
    return img
