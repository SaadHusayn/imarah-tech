"""Puts the team's model code (ml/ in this repo, D-060) on sys.path and imports Ayaan's library.

- ml/face-attendance/src   Ayaan: face attendance (insightface buffalo_l)
- ml/site-monitoring/src   Hadi: safety gear + materials (imported lazily, needs torch)
"""

import sys
from pathlib import Path

ML = Path(__file__).resolve().parents[3] / "ml"
FACE_SRC = ML / "face-attendance" / "src"
SITE_SRC = ML / "site-monitoring" / "src"
for src in (FACE_SRC, SITE_SRC):
    if not src.is_dir():
        raise RuntimeError(f"Model code not found at {src} (expected in this repo under ml/)")
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))

from face_attendance import attendance, recognition, service  # noqa: E402
from face_attendance.attendance import AttendanceStore, start_of_local_day_utc  # noqa: E402
from face_attendance.enrollment_store import EnrollmentStore  # noqa: E402
from face_attendance.service import FaceAttendanceService, ProcessResult  # noqa: E402

__all__ = [
    "AttendanceStore",
    "EnrollmentStore",
    "FaceAttendanceService",
    "ProcessResult",
    "attendance",
    "recognition",
    "service",
    "start_of_local_day_utc",
]
