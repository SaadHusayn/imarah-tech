"""Imports Ayaan's library from the pinned git submodule (vendor/face-attendance/src)."""

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent.parent / "vendor" / "face-attendance" / "src"
if not _SRC.is_dir():
    raise RuntimeError(
        f"Ayaan's face-attendance code not found at {_SRC}. Run: git submodule update --init"
    )
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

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
