"""Safety station (/station/safety): Hadi's PPE model + the cv-spec §4.3 rules (D-065).

Per frame: people + helmet/vest from the model → track ids (IoU tracker) → per track and item a
"missing since" timer. An item missing for `confirm_seconds` without a break is a violation,
sent once per track+item per `cooldown_minutes`. People too small to judge are skipped. The
person's face is matched against the station's gallery (Ayaan's model, same as attendance);
no match → anonymous violation.
"""

import io
import logging
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

import cv2
import numpy as np
from PIL import Image

from station.tracker import IouTracker, Track
from station.vendor import recognition

if TYPE_CHECKING:
    from station.runtime import Station

log = logging.getLogger("station.safety")
DETECTABLE = ("helmet", "vest")  # what Hadi's model can see (cv-spec §4.4 MUST items)
MAX_SNAPSHOT_SIDE = 1280
MAX_SNAPSHOT_BYTES = 1024 * 1024
ID_MAX_TRIES = 10  # face searches per track while gear is missing
ID_RETRY = timedelta(seconds=1)


@dataclass
class TrackState:
    missing_since: dict[str, datetime] = field(default_factory=dict)
    last_sent: dict[str, datetime] = field(default_factory=dict)
    worker_id: str | None = None
    id_score: float | None = None
    face_px: int | None = None
    id_tries: int = 0
    next_try: datetime | None = None


class SafetyMonitor:
    def __init__(self, station: "Station"):
        self.st = station
        self.tracker = IouTracker(min_iou=0.3, max_age_seconds=4.0)
        self.recent: deque[dict[str, Any]] = deque(maxlen=20)
        self.fps_window: deque[datetime] = deque(maxlen=50)

    @property
    def camera_id(self) -> str:
        return f"{self.st.s.camera_id}-safety"

    # ---- config --------------------------------------------------------------------------
    def required(self) -> list[str]:
        ppe = self.st.project_cfg.get("required_ppe", []) if self.st.project_cfg else []
        return [g for g in DETECTABLE if g in ppe]

    def _setting(self, key: str, default: float) -> float:
        return float(self.st.state.settings.get(key, default))

    # ---- frames --------------------------------------------------------------------------
    def process(self, image_bytes: bytes, now: datetime) -> dict[str, Any]:
        if not self.st.state.project_id:
            raise RuntimeError(
                "Station is not configured yet (no successful sync with the backend)"
            )
        model = self.st.ppe_slot.get()
        bgr = _decode(image_bytes)
        res = model.analyze(Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))
        people = res["people"]
        tracks = self.tracker.update([p["box"] for p in people], now)
        self.fps_window.append(now)
        required = self.required()
        confirm = timedelta(seconds=self._setting("confirm_seconds", 5))
        cooldown = timedelta(minutes=self._setting("cooldown_minutes", 10))
        out_people, sent = [], []
        for p, t in zip(people, tracks, strict=True):
            ts: TrackState = t.data.setdefault("s", TrackState())
            missing = [] if p["too_far"] else [g for g in p["missing"] if g in required]
            for g in required:
                if g in missing:
                    ts.missing_since.setdefault(g, now)
                else:
                    ts.missing_since.pop(g, None)
            if (
                missing
                and ts.worker_id is None
                and ts.id_tries < ID_MAX_TRIES
                and (ts.next_try is None or now >= ts.next_try)
            ):
                ts.next_try = now + ID_RETRY  # face search costs ~0.3 s a person on CPU
                self._identify(bgr, p["box"], ts)
            due = [
                g
                for g in missing
                if now - ts.missing_since[g] >= confirm
                and (g not in ts.last_sent or now - ts.last_sent[g] >= cooldown)
            ]
            if due:
                sent.append(self._send(bgr, p, t, ts, due, required, people, now))
                for g in due:
                    ts.last_sent[g] = now
            active = [g for g in missing if g in ts.last_sent and now - ts.last_sent[g] < cooldown]
            if p["too_far"]:
                state = "too_far"
            elif active:
                state = "violation"
            elif missing:
                state = "pending"
            else:
                state = "ok"
            left = [
                max(0.0, (confirm - (now - ts.missing_since[g])).total_seconds())
                for g in missing
                if g not in active
            ]
            out_people.append(
                {
                    "track_id": t.id,
                    "box": p["box"],
                    "state": state,
                    "missing": missing,
                    "seconds_left": round(min(left), 1) if left else None,
                    "worker_name": self._name(ts.worker_id),
                }
            )
        h, w = bgr.shape[:2]
        return {
            "frame": {"w": w, "h": h},
            "required": required,
            "people": out_people,
            "sent": sent,
            "at": now.isoformat(),
        }

    # ---- identification (cv-spec S7) -------------------------------------------------------
    def _identify(self, bgr: np.ndarray, box: list[int], ts: TrackState) -> None:
        ts.id_tries += 1
        svc_settings = self.st.state.settings
        x1, y1, x2, y2 = box
        h = y2 - y1
        crop = bgr[max(0, y1 - int(0.1 * h)) : y2, max(0, x1) : x2]
        if crop.size == 0:
            return
        with self.st._lock:
            faces = self.st.engine.detect(crop)
            if not faces:
                return
            face = max(faces, key=lambda f: getattr(f, "area", 0))
            fw = int(face.box[2]) if hasattr(face, "box") else crop.shape[1]
            if fw < int(svc_settings.get("min_face_px", 40)):
                ts.face_px = fw
                return
            emb = self.st.engine.embed(crop, face)
            res = recognition.recognize(
                emb,
                self.st.enrollment.gallery(self.st.model),
                match_threshold=float(svc_settings.get("match_threshold", 0.45)),
                unknown_threshold=float(svc_settings.get("unknown_threshold", 0.25)),
                margin=float(svc_settings.get("margin", 0.10)),
            )
        ts.face_px = fw
        if res.outcome == recognition.MATCHED and res.worker_id:
            ts.worker_id, ts.id_score = res.worker_id, float(res.score or 0)

    def _name(self, worker_id: str | None) -> str | None:
        m = self.st.members.get(worker_id) if worker_id else None
        return m.full_name if m else None

    # ---- event + snapshot (cv-spec §6.7, S9) -------------------------------------------------
    def _send(
        self,
        bgr: np.ndarray,
        p: dict[str, Any],
        t: Track,
        ts: TrackState,
        due: list[str],
        required: list[str],
        people: list[dict[str, Any]],
        now: datetime,
    ) -> dict[str, Any]:
        h, w = bgr.shape[:2]
        x1, y1, x2, y2 = p["box"]
        conf = float(p.get("conf") or 0.5)
        event = {
            "event_id": str(uuid.uuid4()),
            "project_id": self.st.state.project_id,
            "camera_id": self.camera_id,
            "track_id": f"{self.camera_id}:{t.id}",
            "detected_at": now.isoformat(),
            "violation_duration_seconds": round(
                max((now - ts.missing_since[g]).total_seconds() for g in due), 1
            ),
            "violations": [f"no_{g}" for g in due],
            # model gives no per-item score; the person detection's confidence is used for both
            "ppe": {
                g: {"present": g not in p["missing"], "confidence": round(conf, 2)}
                for g in required
            },
            "person_bbox": {
                "x": max(0, x1),
                "y": max(0, y1),
                "w": max(1, x2 - x1),
                "h": max(1, y2 - y1),
                "frame_w": w,
                "frame_h": h,
            },
            "worker_id": ts.worker_id,
            "id_confidence": round(max(0.0, min(1.0, ts.id_score)), 3) if ts.id_score else None,
            "face_px": ts.face_px,
        }
        self.st.uploads.add(
            "safety", event, snapshot_jpeg(bgr, p, people, due, self._name(ts.worker_id))
        )
        item = {
            "track_id": t.id,
            "violations": event["violations"],
            "worker_name": self._name(ts.worker_id),
            "at": now.isoformat(),
        }
        self.recent.appendleft(item)
        log.info(
            "violation %s track %s (%s)",
            event["violations"],
            t.id,
            item["worker_name"] or "anonymous",
        )
        return item

    def fps(self, now: datetime) -> float:
        return round(len([t for t in self.fps_window if now - t <= timedelta(seconds=10)]) / 10, 2)


def snapshot_jpeg(
    bgr: np.ndarray,
    offender: dict[str, Any],
    people: list[dict[str, Any]],
    due: list[str],
    name: str | None,
) -> bytes:
    img = bgr.copy()
    for q in people:
        if q is offender:
            continue
        a, b, c, d = q["box"]
        cv2.rectangle(img, (a, b), (c, d), (160, 160, 160), 2)
    x1, y1, x2, y2 = offender["box"]
    thick = max(2, img.shape[1] // 320)
    cv2.rectangle(img, (x1, y1), (x2, y2), (40, 40, 230), thick)
    label = ", ".join(f"NO {g.upper()}" for g in due) + (f" - {name}" if name else "")
    scale = max(0.5, img.shape[1] / 1280)
    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
    ty = max(th + 6, y1 - 6)
    cv2.rectangle(img, (x1, ty - th - 6), (x1 + tw + 6, ty + 4), (40, 40, 230), -1)
    cv2.putText(img, label, (x1 + 3, ty), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), thick)
    return encode_jpeg(img)


def encode_jpeg(bgr: np.ndarray) -> bytes:
    h, w = bgr.shape[:2]
    if max(h, w) > MAX_SNAPSHOT_SIDE:
        f = MAX_SNAPSHOT_SIDE / max(h, w)
        bgr = cv2.resize(bgr, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA)
    rgb = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    for q in (85, 70, 55, 40):
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=q)
        if buf.tell() <= MAX_SNAPSHOT_BYTES:
            return buf.getvalue()
    return buf.getvalue()


def _decode(data: bytes) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("not an image")
    return img
