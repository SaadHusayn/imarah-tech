"""Service layer: enroll workers and process camera images into attendance."""
from collections import deque
from dataclasses import dataclass
from datetime import datetime

from face_attendance.attendance import ENTRY, EXIT, AttendanceStore
from face_attendance.enrollment_store import EnrollmentStore
from face_attendance.recognition import MATCHED, recognize

NO_FACE = "no_face"
MULTIPLE_FACES = "multiple_faces"
ACTION_PENDING = "pending_confirmation"

ALERT_NO_FACE = "No face detected. Please face the camera."
ALERT_MULTIPLE_FACES = (
    "More than one face detected. Please make sure only you are in front of "
    "the camera, standing on the marker."
)


@dataclass(frozen=True)
class EnrollResult:
    ok: bool
    reason: str | None = None
    template_count: int = 0


@dataclass(frozen=True)
class ProcessResult:
    """outcome is matched / unknown / uncertain / no_face / multiple_faces.
    worker_id is set ONLY when outcome is matched. For a matched frame,
    attendance_action is 'pending_confirmation' until enough consecutive frames agree;
    nothing is recorded while it is pending. streak = consecutive matching frames so far."""

    outcome: str
    worker_id: str | None = None
    score: float | None = None
    runner_up_score: float | None = None
    attendance_action: str | None = None
    alert: str | None = None
    streak: int | None = None


class FaceAttendanceService:
    """Ties together one face engine, the enrollment store and attendance sessions."""

    def __init__(
        self,
        engine,
        model_name: str,
        enrollment: EnrollmentStore,
        attendance: AttendanceStore,
        match_threshold: float,
        unknown_threshold: float,
        margin: float,
        confirm_frames: int,
        confirm_window_seconds: float,
    ):
        if not isinstance(model_name, str) or not model_name.strip():
            raise ValueError("model_name must be a non-empty string")
        if unknown_threshold > match_threshold:
            raise ValueError("unknown_threshold must not exceed match_threshold")
        if margin < 0:
            raise ValueError("margin must not be negative")
        if not isinstance(confirm_frames, int) or isinstance(confirm_frames, bool) or confirm_frames < 1:
            raise ValueError("confirm_frames must be an integer >= 1")
        if not isinstance(confirm_window_seconds, (int, float)) or confirm_window_seconds <= 0:
            raise ValueError("confirm_window_seconds must be a number > 0")
        self._engine = engine
        self._model_name = model_name.strip()
        self._enrollment = enrollment
        self._attendance = attendance
        self._match_threshold = match_threshold
        self._unknown_threshold = unknown_threshold
        self._margin = margin
        self._confirm_frames = confirm_frames
        self._confirm_window = float(confirm_window_seconds)
        self._tracks: dict[str, tuple[str, deque]] = {}

    def enroll(self, worker_id: str, image_bgr) -> EnrollResult:
        """Store one face template for a worker. Rejects no-face and multi-face photos."""
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise ValueError("worker_id must be a non-empty string")
        faces = self._engine.detect(image_bgr)
        if not faces:
            return EnrollResult(False, NO_FACE, self._enrollment.count(worker_id))
        if len(faces) > 1:
            return EnrollResult(False, MULTIPLE_FACES, self._enrollment.count(worker_id))
        embedding = self._engine.embed(image_bgr, faces[0])
        self._enrollment.add_template(worker_id, self._model_name, embedding)
        return EnrollResult(True, None, self._enrollment.count(worker_id))

    def _track(self, mode: str, worker_id: str, now: datetime) -> tuple[bool, int]:
        """Add one matched frame to this mode's streak. Returns (confirmed, streak length)."""
        track = self._tracks.get(mode)
        if (
            track is None
            or track[0] != worker_id
            or (track[1] and now < track[1][-1])
        ):
            track = (worker_id, deque(maxlen=self._confirm_frames))
            self._tracks[mode] = track
        times = track[1]
        times.append(now)
        confirmed = (
            len(times) == self._confirm_frames
            and (times[-1] - times[0]).total_seconds() <= self._confirm_window
        )
        return confirmed, len(times)

    def process(self, image_bgr, mode: str, now: datetime) -> ProcessResult:
        """One camera image -> identity decision -> attendance (only when confirmed)."""
        if mode not in (ENTRY, EXIT):
            raise ValueError("mode must be 'entry' or 'exit'")
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("now must be a timezone-aware datetime")

        faces = self._engine.detect(image_bgr)
        if not faces:
            self._tracks.pop(mode, None)
            return ProcessResult(NO_FACE, alert=ALERT_NO_FACE)
        if len(faces) > 1:
            self._tracks.pop(mode, None)
            return ProcessResult(MULTIPLE_FACES, alert=ALERT_MULTIPLE_FACES)

        embedding = self._engine.embed(image_bgr, faces[0])
        gallery = self._enrollment.gallery(self._model_name)
        result = recognize(
            embedding,
            gallery,
            match_threshold=self._match_threshold,
            unknown_threshold=self._unknown_threshold,
            margin=self._margin,
        )
        if result.outcome != MATCHED:
            self._tracks.pop(mode, None)
            return ProcessResult(
                result.outcome, None, result.score, result.runner_up_score
            )

        confirmed, streak = self._track(mode, result.worker_id, now)
        if not confirmed:
            return ProcessResult(
                MATCHED,
                result.worker_id,
                result.score,
                result.runner_up_score,
                ACTION_PENDING,
                streak=streak,
            )
        recorded = self._attendance.record(result.worker_id, mode, now)
        return ProcessResult(
            MATCHED,
            result.worker_id,
            result.score,
            result.runner_up_score,
            recorded.action,
            streak=streak,
        )
