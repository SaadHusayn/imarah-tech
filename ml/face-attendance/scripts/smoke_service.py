"""Smoke test: real buffalo_l engine through the service, in-memory databases."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from face_attendance.attendance import AttendanceStore  # noqa: E402
from face_attendance.enrollment_store import EnrollmentStore  # noqa: E402
from face_attendance.insightface_engine import InsightFaceEngine  # noqa: E402
from face_attendance.service import FaceAttendanceService  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
engine = InsightFaceEngine(det_size=320, det_thresh=0.5)
enrollment = EnrollmentStore(":memory:")
attendance = AttendanceStore(":memory:", cooldown_seconds=30)
service = FaceAttendanceService(
    engine, engine.model_name, enrollment, attendance,
    match_threshold=0.4, unknown_threshold=0.2, margin=0.1,
    confirm_frames=1, confirm_window_seconds=5.0,
)


def load(name):
    img = cv2.imread(str(SAMPLES / name))
    if img is None:
        raise SystemExit(f"cannot read {name}")
    return img


t0 = datetime(2026, 10, 25, 4, 0, 0, tzinfo=timezone.utc)

print("ENROLL a1 -> w1:", service.enroll("w1", load("a1.jpg")))
print("ENROLL b1 -> w2:", service.enroll("w2", load("b1.jpg")))
print()
print("ENTRY a2:", service.process(load("a2.jpg"), "entry", t0))
print("EXIT  a2 (+1h):", service.process(load("a2.jpg"), "exit", t0 + timedelta(hours=1)))
print("ENTRY b1:", service.process(load("b1.jpg"), "entry", t0))
print("ENTRY blank:", service.process(np.zeros((240, 320, 3), dtype=np.uint8), "entry", t0))
print()
print("sessions:")
for row in attendance.sessions():
    print(" ", row)
print("anomalies:", attendance.anomalies())
