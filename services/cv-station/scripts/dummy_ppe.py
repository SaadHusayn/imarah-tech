"""Dummy PPE detector: sends made-up safety violations through the real contract
(POST /safety-events, cv-spec §6.7) until Hadi's safety-gear model is integrated.

    .venv/bin/python -m scripts.dummy_ppe              # 5 events now
    .venv/bin/python -m scripts.dummy_ppe --count 20 --every 30   # one every 30 s

Uses the same .env (backend URL + device API key) as the station. Snapshots are
synthetic drawings, clearly labelled DUMMY so nobody mistakes them for real footage.
"""

import argparse
import io
import json
import random
import time
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from PIL import Image, ImageDraw

from station.backend import Backend
from station.config import get_settings

TYPES = ["no_helmet", "no_vest", "no_boots", "no_gloves"]
ITEM = {"no_helmet": "helmet", "no_vest": "vest", "no_boots": "boots", "no_gloves": "gloves"}


def snapshot(missing: list[str], bbox: dict[str, int], name: str | None) -> bytes:
    img = Image.new("RGB", (bbox["frame_w"], bbox["frame_h"]), (96, 104, 112))
    d = ImageDraw.Draw(img)
    d.rectangle([0, int(img.height * 0.7), img.width, img.height], fill=(140, 120, 90))  # ground
    x, y, w, h = bbox["x"], bbox["y"], bbox["w"], bbox["h"]
    d.ellipse([x + w * 0.3, y, x + w * 0.7, y + h * 0.18], fill=(210, 170, 140))  # head
    d.rectangle([x + w * 0.2, y + h * 0.18, x + w * 0.8, y + h * 0.6], fill=(60, 90, 160))  # body
    d.rectangle([x + w * 0.25, y + h * 0.6, x + w * 0.75, y + h], fill=(50, 50, 60))  # legs
    d.rectangle([x, y, x + w, y + h], outline=(230, 30, 30), width=4)
    d.text(
        (x, max(0, y - 16)),
        ", ".join(m.replace("_", " ").upper() for m in missing),
        fill=(255, 60, 60),
    )
    d.text((10, 10), "DUMMY PPE EVENT (no model yet)", fill=(255, 255, 0))
    if name:
        d.text((10, 26), f"ID: {name}", fill=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--every", type=float, default=0, help="seconds between events (0 = all now)")
    ap.add_argument("--anonymous-share", type=float, default=0.3)
    args = ap.parse_args()

    s = get_settings()
    backend = Backend(s.imarah_backend_url, s.imarah_cv_api_key, s.request_timeout_seconds)
    cfg = backend.config()
    project = next(
        (p for p in cfg["projects"] if p["project_id"] == s.station_project_id), cfg["projects"][0]
    )
    roster = [
        w
        for w in backend.workers(project["project_id"])["workers"]
        if w["assigned_to_project"] and w["status"] == "active"
    ]
    client = httpx.Client(
        base_url=backend.base_url, headers={"X-API-Key": s.imarah_cv_api_key}, timeout=10
    )
    print(f"project {project['name']}: {len(roster)} workers on site")
    for i in range(args.count):
        missing = random.sample(TYPES, k=random.choice([1, 1, 1, 2]))
        worker = (
            None if not roster or random.random() < args.anonymous_share else random.choice(roster)
        )
        fw, fh = 960, 540
        w = random.randint(90, 160)
        h = int(w * 2.4)
        bbox = {
            "x": random.randint(0, fw - w),
            "y": random.randint(20, fh - h),
            "w": w,
            "h": h,
            "frame_w": fw,
            "frame_h": fh,
        }
        ppe = {
            ITEM[t]: {"present": False, "confidence": round(random.uniform(0.7, 0.97), 2)}
            for t in missing
        }
        for t in set(TYPES) - set(missing):
            ppe[ITEM[t]] = {"present": True, "confidence": round(random.uniform(0.7, 0.97), 2)}
        event = {
            "event_id": str(uuid.uuid4()),
            "project_id": project["project_id"],
            "camera_id": "site-01-dummy",
            "track_id": f"site-01-dummy:{random.randint(1, 9999)}",
            "detected_at": (
                datetime.now(UTC) - timedelta(seconds=random.randint(0, 60))
            ).isoformat(),
            "violation_duration_seconds": round(random.uniform(5, 30), 1),
            "violations": missing,
            "ppe": ppe,
            "person_bbox": bbox,
            "worker_id": worker["worker_id"] if worker else None,
            "id_confidence": round(random.uniform(0.5, 0.8), 2) if worker else None,
            "face_px": random.randint(40, 90) if worker else None,
        }
        jpg = snapshot(missing, bbox, worker["full_name"] if worker else None)
        r = client.post(
            "/safety-events",
            data={"event": json.dumps(event)},
            files={"snapshot": ("s.jpg", jpg, "image/jpeg")},
        )
        who = worker["full_name"] if worker else "unidentified"
        print(
            f"[{i + 1}/{args.count}] {', '.join(missing)} — {who}: "
            f"HTTP {r.status_code} {r.json().get('status')}"
        )
        if args.every and i + 1 < args.count:
            time.sleep(args.every)


if __name__ == "__main__":
    main()
