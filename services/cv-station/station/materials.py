"""Materials station (/station/materials): Hadi's materials model + zones from the backend.

Tracking state (item ids, zone states) is kept in SQLite so a restart doesn't lose it (D-066).
What the backend gets (contract v1.2): counts per label, zone states and — the part that
matters — items or zones that went *used* since the last report; the backend turns those into
suggested consumptions a site manager confirms (D-062).
"""

import json
import logging
import sqlite3
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import cv2
import numpy as np
from PIL import Image

from station.safety import _decode, encode_jpeg

if TYPE_CHECKING:
    from station.runtime import Station

log = logging.getLogger("station.materials")
DEFAULT_LABELS = ["cement bags", "bricks", "concrete blocks", "steel rebar", "sand"]
CONFIRM = {"accurate": 2, "fast": 3}  # frames in a row; accurate frames are ~8 s apart on CPU
REPORT_EVERY = timedelta(minutes=5)
SNAPSHOT_EVERY = timedelta(minutes=15)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    key TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    meta TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def _new_meta() -> dict[str, Any]:
    # reported: item ids already reported used · item_zone: zone an item was last present in
    # zone_status: last reported zone status · zone_items: zones that ever held separate items
    return {
        "reported": [],
        "item_zone": {},
        "zone_status": {},
        "zone_items": [],
        "last_report": None,
        "last_snapshot": None,
        "last_counts": None,
    }


class MaterialsStore:
    def __init__(self, path: Path | str):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def load(self, key: str) -> tuple[dict[str, Any], dict[str, Any]]:
        from site_monitoring import state as sm_state

        with self._lock:
            row = self._conn.execute(
                "SELECT state, meta FROM sessions WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return sm_state.new_state(), _new_meta()
        return sm_state.loads(row[0]), {**_new_meta(), **json.loads(row[1])}

    def save(self, key: str, state: dict[str, Any], meta: dict[str, Any], now: datetime) -> None:
        from site_monitoring import state as sm_state

        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO sessions (key, state, meta, updated_at)"
                " VALUES (?, ?, ?, ?)",
                (key, sm_state.dumps(state), json.dumps(meta), now.isoformat()),
            )

    def reset(self, key: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM sessions WHERE key = ?", (key,))


def _center_in(box: list[int], zone_px: list[float]) -> bool:
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return zone_px[0] <= cx <= zone_px[2] and zone_px[1] <= cy <= zone_px[3]


class MaterialsMonitor:
    def __init__(self, station: "Station"):
        self.st = station
        self.store = MaterialsStore(station.s.data_dir / "materials.db")
        self.zones: list[dict[str, Any]] = []
        self.zones_for: str | None = None
        self.recent: deque[dict[str, Any]] = deque(maxlen=20)
        self.fps_window: deque[datetime] = deque(maxlen=20)
        self.last_seconds: float | None = None
        self._lock = threading.Lock()  # one frame at a time (state is read-modify-write)

    @property
    def camera_id(self) -> str:
        return f"{self.st.s.camera_id}-materials"

    @property
    def key(self) -> str:
        return f"{self.st.state.project_id}:{self.camera_id}"

    # ---- config ----------------------------------------------------------------------------
    def materials(self) -> list[dict[str, Any]]:
        return list(self.st.project_cfg.get("materials", [])) if self.st.project_cfg else []

    def labels(self) -> list[str]:
        """What to ask the model for: camera labels in the catalogue + names of zone materials."""
        mats = {m["material_id"]: m for m in self.materials()}
        out = {m["cv_label"] for m in mats.values() if m.get("cv_label")}
        for z in self.zones:
            m = mats.get(str(z.get("material_id")))
            if m:
                out.add(m.get("cv_label") or m["name"].lower())
        return sorted(out) or list(DEFAULT_LABELS)

    def load_zones(self, force: bool = False) -> list[dict[str, Any]]:
        if not self.st.state.project_id:
            raise RuntimeError(
                "Station is not configured yet (no successful sync with the backend)"
            )
        if force or self.zones_for != self.key:
            self.zones = self.st.backend.material_zones(self.st.state.project_id, self.camera_id)
            self.zones_for = self.key
        return self.zones

    def save_zones(self, zones: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not self.st.state.project_id:
            raise RuntimeError(
                "Station is not configured yet (no successful sync with the backend)"
            )
        self.zones = self.st.backend.put_material_zones(
            self.st.state.project_id, self.camera_id, zones
        )
        self.zones_for = self.key
        return self.zones

    def reset(self) -> None:
        self.store.reset(self.key)

    # ---- frames ----------------------------------------------------------------------------
    def process(self, image_bytes: bytes, accurate: bool, now: datetime) -> dict[str, Any]:
        model = self.st.materials_slot.get()
        mode = "accurate" if accurate and getattr(model, "owl_loaded", False) else "fast"
        zones = self.load_zones()
        bgr = _decode(image_bytes)
        h, w = bgr.shape[:2]
        rgb = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
        with self._lock:
            state, meta = self.store.load(self.key)
            t0 = time.monotonic()
            zone_list = [(z["zone_key"], list(z["box"])) for z in zones]
            res = model.analyze(
                rgb, state, zone_list, self.labels(), CONFIRM[mode], mode == "accurate"
            )
            self.last_seconds = round(time.monotonic() - t0, 2)
            used = self._diff(res, zones, meta, w, h)
            counts = [
                {"label": k, "present": v["present"], "used": v["used"]}
                for k, v in sorted(res["counts"]["by_material"].items())
            ]
            zone_rows = [
                {
                    "zone_key": z["id"],
                    "sees": z["sees"],
                    "status": z["status"],
                    "label": z.get("material"),
                }
                for z in res["zones"]
            ]
            sent = self._maybe_report(bgr, res, zones, counts, zone_rows, used, mode, meta, now)
            self.store.save(self.key, state, meta, now)
        self.fps_window.append(now)
        names = {z["zone_key"]: z for z in zones}
        return {
            "frame": {"w": w, "h": h},
            "mode": mode,
            "accurate_ready": bool(getattr(model, "owl_loaded", False)),
            "seconds": self.last_seconds,
            "labels": self.labels(),
            "items": res["items"],
            "detections": res.get("detections", []),
            "zones": [
                {
                    **r,
                    "name": names.get(r["zone_key"], {}).get("name"),
                    "material_name": names.get(r["zone_key"], {}).get("material_name"),
                }
                for r in zone_rows
            ],
            "counts": counts,
            "used": used,
            "reported": sent,
            "at": now.isoformat(),
        }

    def _diff(
        self, res: dict[str, Any], zones: list[dict[str, Any]], meta: dict[str, Any], w: int, h: int
    ) -> list[dict[str, Any]]:
        """Items/zones that went used since the last frame → used entries (contract v1.2)."""
        zone_px = {
            z["zone_key"]: [z["box"][0] * w, z["box"][1] * h, z["box"][2] * w, z["box"][3] * h]
            for z in zones
        }
        reported = set(meta["reported"])
        zone_items = set(meta["zone_items"])
        groups: dict[tuple[str, str | None], list[int]] = {}
        for it in res["items"]:
            iid = str(it["id"])
            if it["status"] == "present":
                reported.discard(iid)  # put back: can be used again later
                zk = next((k for k, px in zone_px.items() if _center_in(it["box"], px)), None)
                if zk:
                    meta["item_zone"][iid] = zk
                    zone_items.add(zk)
            elif iid not in reported:
                reported.add(iid)
                groups.setdefault((it["label"], meta["item_zone"].get(iid)), []).append(it["id"])
        used: list[dict[str, Any]] = [
            {"kind": "items", "label": label, "count": len(ids), "zone_key": zk, "item_ids": ids}
            for (label, zk), ids in sorted(groups.items(), key=lambda g: (g[0][0], g[0][1] or ""))
        ]
        for z in res["zones"]:
            before = meta["zone_status"].get(z["id"])
            meta["zone_status"][z["id"]] = z["status"]
            # a pile/stack zone emptied; zones holding separate items are covered by the items
            if (
                z["status"] == "used"
                and before == "present"
                and z["id"] not in zone_items
                and z.get("material")
            ):
                used.append({"kind": "zone", "label": z["material"], "zone_key": z["id"]})
        meta["reported"] = sorted(reported)
        meta["zone_items"] = sorted(zone_items)
        return used

    def _maybe_report(
        self,
        bgr: np.ndarray,
        res: dict[str, Any],
        zones: list[dict[str, Any]],
        counts: list[dict[str, Any]],
        zone_rows: list[dict[str, Any]],
        used: list[dict[str, Any]],
        mode: str,
        meta: dict[str, Any],
        now: datetime,
    ) -> bool:
        sig = json.dumps([counts, [(z["zone_key"], z["status"]) for z in zone_rows]])
        last = datetime.fromisoformat(meta["last_report"]) if meta["last_report"] else None
        if not used and sig == meta["last_counts"] and last and now - last < REPORT_EVERY:
            return False
        last_snap = datetime.fromisoformat(meta["last_snapshot"]) if meta["last_snapshot"] else None
        snapshot = None
        if used or last_snap is None or now - last_snap >= SNAPSHOT_EVERY:
            snapshot = encode_jpeg(annotate(bgr, res, zones))
            meta["last_snapshot"] = now.isoformat()
        event = {
            "event_id": str(uuid.uuid4()),
            "project_id": self.st.state.project_id,
            "camera_id": self.camera_id,
            "observed_at": now.isoformat(),
            "mode": mode,
            "counts": counts,
            "zones": zone_rows,
            "used": used,
        }
        self.st.uploads.add("materials", event, snapshot)
        meta["last_report"], meta["last_counts"] = now.isoformat(), sig
        for u in used:
            self.recent.appendleft({**u, "at": now.isoformat()})
        if used:
            log.info("materials used: %s", used)
        return True

    def fps(self, now: datetime) -> float:
        return round(len([t for t in self.fps_window if now - t <= timedelta(seconds=60)]) / 60, 3)


def annotate(bgr: np.ndarray, res: dict[str, Any], zones: list[dict[str, Any]]) -> np.ndarray:
    img = bgr.copy()
    h, w = img.shape[:2]
    t = max(2, w // 400)
    scale = max(0.5, w / 1400)
    for z in zones:
        b = z["box"]
        p1, p2 = (int(b[0] * w), int(b[1] * h)), (int(b[2] * w), int(b[3] * h))
        cv2.rectangle(img, p1, p2, (230, 180, 40), t)
        cv2.putText(
            img,
            f"{z['zone_key']} {z['name']}",
            (p1[0] + 4, p1[1] + int(22 * scale)),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            (230, 180, 40),
            t,
        )
    for it in res["items"]:
        x1, y1, x2, y2 = it["box"]
        color = (60, 180, 60) if it["status"] == "present" else (40, 40, 230)
        cv2.rectangle(img, (x1, y1), (x2, y2), color, t)
        cv2.putText(
            img,
            f"#{it['id']} {it['label']}",
            (x1 + 3, max(14, y1 - 5)),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale * 0.8,
            color,
            t,
        )
    return img
