from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from face_attendance.attendance import (
    ACTION_CLOSED,
    ACTION_IGNORED_REPEAT,
    ACTION_OPENED,
    AttendanceStore,
)
from face_attendance.enrollment_store import EnrollmentStore
from face_attendance.recognition import MATCHED, UNCERTAIN, UNKNOWN
from face_attendance.service import (
    ALERT_MULTIPLE_FACES,
    ACTION_PENDING,
    ALERT_NO_FACE,
    MULTIPLE_FACES,
    NO_FACE,
    FaceAttendanceService,
)

BASE = datetime(2026, 10, 25, 4, 0, 0, tzinfo=timezone.utc)
IMG = np.zeros((10, 10, 3), dtype=np.uint8)
A = [1.0, 0.0, 0.0]
B = [0.0, 1.0, 0.0]


@dataclass
class FakeFace:
    vec: list


class FakeEngine:
    def __init__(self):
        self.faces = []
        self.detect_calls = 0
        self.embed_calls = 0

    def detect(self, image):
        self.detect_calls += 1
        return list(self.faces)

    def embed(self, image, face):
        self.embed_calls += 1
        return np.asarray(face.vec, dtype=np.float32)


def t(seconds):
    return BASE + timedelta(seconds=seconds)


@pytest.fixture
def env(tmp_path):
    engine = FakeEngine()
    enrollment = EnrollmentStore(tmp_path / "e.db")
    attendance = AttendanceStore(tmp_path / "a.db", cooldown_seconds=30)
    service = FaceAttendanceService(
        engine, "fake", enrollment, attendance,
        match_threshold=0.5, unknown_threshold=0.2, margin=0.1,
        confirm_frames=1, confirm_window_seconds=5.0,
    )
    yield engine, enrollment, attendance, service
    enrollment.close()
    attendance.close()


def enroll_two(engine, service):
    engine.faces = [FakeFace(A)]
    assert service.enroll("w1", IMG).ok
    engine.faces = [FakeFace(B)]
    assert service.enroll("w2", IMG).ok


def test_enroll_stores_template(env):
    engine, enrollment, _, service = env
    engine.faces = [FakeFace(A)]
    r = service.enroll("w1", IMG)
    assert r.ok and r.reason is None and r.template_count == 1
    assert enrollment.count("w1") == 1
    assert len(enrollment.gallery("fake")) == 1


def test_enroll_no_face_rejected(env):
    engine, enrollment, _, service = env
    engine.faces = []
    r = service.enroll("w1", IMG)
    assert not r.ok and r.reason == NO_FACE
    assert enrollment.count("w1") == 0


def test_enroll_multiple_faces_rejected(env):
    engine, enrollment, _, service = env
    engine.faces = [FakeFace(A), FakeFace(B)]
    r = service.enroll("w1", IMG)
    assert not r.ok and r.reason == MULTIPLE_FACES
    assert enrollment.count("w1") == 0
    assert engine.embed_calls == 0


def test_enroll_empty_worker_id_rejected(env):
    engine, _, _, service = env
    engine.faces = [FakeFace(A)]
    with pytest.raises(ValueError):
        service.enroll("  ", IMG)
    assert engine.detect_calls == 0


def test_enroll_multiple_templates_accumulate(env):
    engine, enrollment, _, service = env
    engine.faces = [FakeFace(A)]
    service.enroll("w1", IMG)
    r = service.enroll("w1", IMG)
    assert r.template_count == 2
    assert enrollment.count("w1") == 2


def test_process_matched_entry_opens_session(env):
    engine, _, attendance, service = env
    enroll_two(engine, service)
    engine.faces = [FakeFace(A)]
    r = service.process(IMG, "entry", t(0))
    assert r.outcome == MATCHED
    assert r.worker_id == "w1"
    assert r.attendance_action == ACTION_OPENED
    assert r.alert is None
    assert len(attendance.sessions("w1")) == 1


def test_process_matched_exit_closes_session(env):
    engine, _, attendance, service = env
    enroll_two(engine, service)
    engine.faces = [FakeFace(A)]
    service.process(IMG, "entry", t(0))
    r = service.process(IMG, "exit", t(3600))
    assert r.attendance_action == ACTION_CLOSED
    assert attendance.sessions("w1")[0]["duration_seconds"] == pytest.approx(3600.0)


def test_process_repeat_within_cooldown_ignored(env):
    engine, _, attendance, service = env
    enroll_two(engine, service)
    engine.faces = [FakeFace(A)]
    service.process(IMG, "entry", t(0))
    r = service.process(IMG, "entry", t(5))
    assert r.outcome == MATCHED
    assert r.attendance_action == ACTION_IGNORED_REPEAT
    assert len(attendance.sessions("w1")) == 1


def test_process_no_face(env):
    engine, _, attendance, service = env
    enroll_two(engine, service)
    engine.faces = []
    r = service.process(IMG, "entry", t(0))
    assert r.outcome == NO_FACE
    assert r.alert == ALERT_NO_FACE
    assert r.worker_id is None
    assert attendance.sessions() == []


def test_process_multiple_faces_alerts_and_records_nothing(env):
    engine, _, attendance, service = env
    enroll_two(engine, service)
    engine.faces = [FakeFace(A), FakeFace(B)]
    embeds_before = engine.embed_calls
    r = service.process(IMG, "entry", t(0))
    assert r.outcome == MULTIPLE_FACES
    assert r.alert == ALERT_MULTIPLE_FACES
    assert r.worker_id is None
    assert r.attendance_action is None
    assert attendance.sessions() == []
    assert engine.embed_calls == embeds_before


def test_process_unknown_records_nothing(env):
    engine, _, attendance, service = env
    enroll_two(engine, service)
    engine.faces = [FakeFace([0.0, 0.0, 1.0])]
    r = service.process(IMG, "entry", t(0))
    assert r.outcome == UNKNOWN
    assert r.worker_id is None
    assert r.attendance_action is None
    assert attendance.sessions() == []


def test_process_uncertain_records_nothing(env):
    engine, _, attendance, service = env
    enroll_two(engine, service)
    engine.faces = [FakeFace([0.4, 0.0, 0.9165151390])]
    r = service.process(IMG, "entry", t(0))
    assert r.outcome == UNCERTAIN
    assert r.worker_id is None
    assert attendance.sessions() == []


def test_process_invalid_mode_rejected_before_detection(env):
    engine, _, attendance, service = env
    with pytest.raises(ValueError):
        service.process(IMG, "enter", t(0))
    assert engine.detect_calls == 0
    assert attendance.sessions() == []


def test_process_naive_timestamp_rejected(env):
    engine, _, attendance, service = env
    with pytest.raises(ValueError):
        service.process(IMG, "entry", datetime(2026, 10, 25, 4, 0, 0))
    assert engine.detect_calls == 0
    assert attendance.sessions() == []


def test_gallery_only_uses_matching_model(env):
    engine, enrollment, attendance, service = env
    enrollment.add_template("w9", "other_model", A)
    engine.faces = [FakeFace(A)]
    r = service.process(IMG, "entry", t(0))
    assert r.outcome == UNKNOWN
    assert attendance.sessions() == []


@pytest.fixture
def env3(tmp_path):
    engine = FakeEngine()
    enrollment = EnrollmentStore(tmp_path / "e3.db")
    attendance = AttendanceStore(tmp_path / "a3.db", cooldown_seconds=30)
    service = FaceAttendanceService(
        engine, "fake", enrollment, attendance,
        match_threshold=0.5, unknown_threshold=0.2, margin=0.1,
        confirm_frames=3, confirm_window_seconds=5.0,
    )
    yield engine, attendance, service
    enrollment.close()
    attendance.close()


def enroll_ab(engine, service):
    engine.faces = [FakeFace(A)]
    assert service.enroll("w1", IMG).ok
    engine.faces = [FakeFace(B)]
    assert service.enroll("w2", IMG).ok


def test_single_matching_frame_is_pending_and_records_nothing(env3):
    engine, attendance, service = env3
    enroll_ab(engine, service)
    engine.faces = [FakeFace(A)]
    r = service.process(IMG, "entry", t(0))
    assert r.outcome == MATCHED
    assert r.worker_id == "w1"
    assert r.attendance_action == ACTION_PENDING
    assert r.streak == 1
    assert attendance.sessions() == []


def test_three_consecutive_frames_within_window_confirm(env3):
    engine, attendance, service = env3
    enroll_ab(engine, service)
    engine.faces = [FakeFace(A)]
    assert service.process(IMG, "entry", t(0)).attendance_action == ACTION_PENDING
    assert service.process(IMG, "entry", t(1)).attendance_action == ACTION_PENDING
    r = service.process(IMG, "entry", t(2))
    assert r.attendance_action == ACTION_OPENED
    assert r.streak == 3
    assert len(attendance.sessions("w1")) == 1


def test_frames_after_confirmation_are_ignored_repeats(env3):
    engine, attendance, service = env3
    enroll_ab(engine, service)
    engine.faces = [FakeFace(A)]
    for s in (0, 1, 2):
        service.process(IMG, "entry", t(s))
    r = service.process(IMG, "entry", t(3))
    assert r.attendance_action == ACTION_IGNORED_REPEAT
    assert len(attendance.sessions("w1")) == 1
    assert attendance.anomalies() == []


def test_other_worker_in_between_resets_streak(env3):
    engine, attendance, service = env3
    enroll_ab(engine, service)
    engine.faces = [FakeFace(A)]
    service.process(IMG, "entry", t(0))
    service.process(IMG, "entry", t(1))
    engine.faces = [FakeFace(B)]
    assert service.process(IMG, "entry", t(2)).streak == 1
    engine.faces = [FakeFace(A)]
    r = service.process(IMG, "entry", t(3))
    assert r.attendance_action == ACTION_PENDING
    assert r.streak == 1
    assert attendance.sessions() == []


def test_unknown_and_no_face_reset_streak(env3):
    engine, attendance, service = env3
    enroll_ab(engine, service)
    engine.faces = [FakeFace(A)]
    service.process(IMG, "entry", t(0))
    service.process(IMG, "entry", t(1))
    engine.faces = [FakeFace([0.0, 0.0, 1.0])]
    assert service.process(IMG, "entry", t(2)).outcome == UNKNOWN
    engine.faces = [FakeFace(A)]
    assert service.process(IMG, "entry", t(3)).streak == 1
    service.process(IMG, "entry", t(4))
    engine.faces = []
    assert service.process(IMG, "entry", t(5)).outcome == NO_FACE
    engine.faces = [FakeFace(A)]
    assert service.process(IMG, "entry", t(6)).streak == 1
    assert attendance.sessions() == []


def test_multiple_faces_reset_streak(env3):
    engine, attendance, service = env3
    enroll_ab(engine, service)
    engine.faces = [FakeFace(A)]
    service.process(IMG, "entry", t(0))
    service.process(IMG, "entry", t(1))
    engine.faces = [FakeFace(A), FakeFace(B)]
    assert service.process(IMG, "entry", t(2)).outcome == MULTIPLE_FACES
    engine.faces = [FakeFace(A)]
    assert service.process(IMG, "entry", t(3)).streak == 1
    assert attendance.sessions() == []


def test_too_slow_streak_never_confirms(env3):
    engine, attendance, service = env3
    enroll_ab(engine, service)
    engine.faces = [FakeFace(A)]
    for s in (0, 10, 20, 30):
        r = service.process(IMG, "entry", t(s))
        assert r.attendance_action == ACTION_PENDING
    assert attendance.sessions() == []


def test_slow_start_then_fast_frames_confirm(env3):
    engine, attendance, service = env3
    enroll_ab(engine, service)
    engine.faces = [FakeFace(A)]
    service.process(IMG, "entry", t(0))
    service.process(IMG, "entry", t(20))
    service.process(IMG, "entry", t(21))
    r = service.process(IMG, "entry", t(22))
    assert r.attendance_action == ACTION_OPENED


def test_modes_are_tracked_separately(env3):
    engine, attendance, service = env3
    enroll_ab(engine, service)
    engine.faces = [FakeFace(A)]
    service.process(IMG, "entry", t(0))
    service.process(IMG, "entry", t(1))
    r = service.process(IMG, "exit", t(2))
    assert r.attendance_action == ACTION_PENDING
    assert r.streak == 1


def test_confirmation_parameters_validated(tmp_path):
    enrollment = EnrollmentStore(tmp_path / "ev.db")
    attendance = AttendanceStore(tmp_path / "av.db", cooldown_seconds=30)
    base = dict(match_threshold=0.5, unknown_threshold=0.2, margin=0.1)
    for frames, window in ((0, 5.0), (-1, 5.0), (True, 5.0), (3, 0), (3, -1.0)):
        with pytest.raises(ValueError):
            FaceAttendanceService(
                FakeEngine(), "fake", enrollment, attendance,
                confirm_frames=frames, confirm_window_seconds=window, **base,
            )
    enrollment.close()
    attendance.close()

