from datetime import datetime, timedelta, timezone

import pytest

from face_attendance.attendance import (
    ACTION_CLOSED,
    ACTION_ENTRY_WHILE_OPEN,
    ACTION_IGNORED_REPEAT,
    ACTION_NO_OPEN_SESSION,
    ACTION_OPENED,
    CLOSED,
    INCOMPLETE,
    OPEN,
    AttendanceStore,
    start_of_local_day_utc,
)

BASE = datetime(2026, 10, 25, 4, 0, 0, tzinfo=timezone.utc)


def t(seconds):
    return BASE + timedelta(seconds=seconds)


@pytest.fixture
def store(tmp_path):
    s = AttendanceStore(tmp_path / "att.db", cooldown_seconds=30)
    yield s
    s.close()


def test_entry_opens_session(store):
    r = store.record("w1", "entry", t(0))
    assert r.action == ACTION_OPENED
    rows = store.sessions("w1")
    assert len(rows) == 1
    assert rows[0]["status"] == OPEN
    assert rows[0]["exit_utc"] is None


def test_entry_repeat_within_cooldown_ignored(store):
    store.record("w1", "entry", t(0))
    r = store.record("w1", "entry", t(10))
    assert r.action == ACTION_IGNORED_REPEAT
    assert len(store.sessions("w1")) == 1
    assert store.anomalies() == []


def test_entry_while_open_after_cooldown_is_anomaly(store):
    store.record("w1", "entry", t(0))
    r = store.record("w1", "entry", t(60))
    assert r.action == ACTION_ENTRY_WHILE_OPEN
    assert len(store.sessions("w1")) == 1
    assert [a["kind"] for a in store.anomalies("w1")] == [ACTION_ENTRY_WHILE_OPEN]


def test_exit_closes_and_computes_duration(store):
    store.record("w1", "entry", t(0))
    r = store.record("w1", "exit", t(3600))
    assert r.action == ACTION_CLOSED
    row = store.sessions("w1")[0]
    assert row["status"] == CLOSED
    assert row["duration_seconds"] == pytest.approx(3600.0)


def test_exit_without_open_session_is_anomaly_and_fabricates_nothing(store):
    r = store.record("w1", "exit", t(0))
    assert r.action == ACTION_NO_OPEN_SESSION
    assert r.session_id is None
    assert store.sessions() == []
    assert [a["kind"] for a in store.anomalies("w1")] == [ACTION_NO_OPEN_SESSION]


def test_exit_repeat_after_close_within_cooldown_ignored(store):
    store.record("w1", "entry", t(0))
    store.record("w1", "exit", t(100))
    r = store.record("w1", "exit", t(110))
    assert r.action == ACTION_IGNORED_REPEAT
    assert store.anomalies() == []
    assert len(store.sessions("w1")) == 1


def test_exit_repeat_after_cooldown_is_anomaly(store):
    store.record("w1", "entry", t(0))
    store.record("w1", "exit", t(100))
    r = store.record("w1", "exit", t(200))
    assert r.action == ACTION_NO_OPEN_SESSION
    assert len(store.anomalies("w1")) == 1


def test_exit_before_entry_rejected_and_session_stays_open(store):
    store.record("w1", "entry", t(100))
    with pytest.raises(ValueError):
        store.record("w1", "exit", t(50))
    assert store.sessions("w1")[0]["status"] == OPEN


def test_exit_shortly_after_entry_still_closes(store):
    store.record("w1", "entry", t(0))
    r = store.record("w1", "exit", t(5))
    assert r.action == ACTION_CLOSED
    assert store.sessions("w1")[0]["duration_seconds"] == pytest.approx(5.0)


def test_naive_timestamp_rejected(store):
    with pytest.raises(ValueError):
        store.record("w1", "entry", datetime(2026, 10, 25, 4, 0, 0))
    assert store.sessions() == []


def test_non_utc_timezone_converted_to_utc(store):
    karachi = timezone(timedelta(hours=5))
    store.record("w1", "entry", datetime(2026, 10, 25, 9, 0, 0, tzinfo=karachi))
    assert store.sessions("w1")[0]["entry_utc"].startswith("2026-10-25T04:00:00")


def test_invalid_inputs_rejected(store):
    with pytest.raises(ValueError):
        store.record("w1", "enter", t(0))
    with pytest.raises(ValueError):
        store.record("", "entry", t(0))
    assert store.sessions() == []


def test_multiple_sessions_and_worker_seconds(store):
    store.record("w1", "entry", t(0))
    store.record("w1", "exit", t(3600))
    store.record("w1", "entry", t(7200))
    store.record("w1", "exit", t(9000))
    assert len(store.sessions("w1")) == 2
    assert store.worker_seconds("w1", t(-1), t(10000)) == pytest.approx(5400.0)
    assert store.worker_seconds("w1", t(5000), t(10000)) == pytest.approx(1800.0)


def test_workers_are_independent(store):
    assert store.record("w1", "entry", t(0)).action == ACTION_OPENED
    assert store.record("w2", "entry", t(0)).action == ACTION_OPENED
    assert len(store.sessions()) == 2


def test_mark_incomplete_before_flags_only_old_open_sessions(store):
    store.record("w1", "entry", t(0))
    store.record("w2", "entry", t(0))
    store.record("w2", "exit", t(100))
    store.record("w3", "entry", t(5000))
    assert store.mark_incomplete_before(t(1000)) == 1
    w1 = store.sessions("w1")[0]
    assert w1["status"] == INCOMPLETE
    assert w1["duration_seconds"] is None
    assert store.sessions("w2")[0]["status"] == CLOSED
    assert store.sessions("w3")[0]["status"] == OPEN


def test_new_entry_after_incomplete_opens_new_session(store):
    store.record("w1", "entry", t(0))
    store.mark_incomplete_before(t(100))
    r = store.record("w1", "entry", t(200))
    assert r.action == ACTION_OPENED
    assert len(store.sessions("w1")) == 2


def test_incomplete_sessions_do_not_count_as_hours(store):
    store.record("w1", "entry", t(0))
    store.mark_incomplete_before(t(100))
    assert store.worker_seconds("w1", t(-1), t(10000)) == 0.0


def test_persists_across_reopen(tmp_path):
    path = tmp_path / "persist.db"
    first = AttendanceStore(path, cooldown_seconds=30)
    first.record("w1", "entry", t(0))
    first.close()
    second = AttendanceStore(path, cooldown_seconds=30)
    assert second.sessions("w1", status=OPEN)[0]["worker_id"] == "w1"
    assert second.record("w1", "exit", t(600)).action == ACTION_CLOSED
    second.close()


def test_negative_cooldown_rejected(tmp_path):
    with pytest.raises(ValueError):
        AttendanceStore(tmp_path / "x.db", cooldown_seconds=-1)


def test_start_of_local_day_karachi():
    now = datetime(2026, 10, 25, 10, 0, 0, tzinfo=timezone.utc)
    assert start_of_local_day_utc(now, 5) == datetime(2026, 10, 24, 19, 0, 0, tzinfo=timezone.utc)
    late = datetime(2026, 10, 25, 20, 0, 0, tzinfo=timezone.utc)
    assert start_of_local_day_utc(late, 5) == datetime(2026, 10, 25, 19, 0, 0, tzinfo=timezone.utc)


def test_start_of_local_day_rejects_naive():
    with pytest.raises(ValueError):
        start_of_local_day_utc(datetime(2026, 10, 25, 10, 0, 0), 5)


def test_standing_at_entry_for_minutes_gives_one_session_and_no_anomalies(store):
    assert store.record("w1", "entry", t(0)).action == ACTION_OPENED
    for s in range(10, 601, 10):
        assert store.record("w1", "entry", t(s)).action == ACTION_IGNORED_REPEAT
    assert len(store.sessions("w1")) == 1
    assert store.anomalies() == []


def test_standing_at_exit_for_minutes_closes_once_and_no_anomalies(store):
    store.record("w1", "entry", t(0))
    assert store.record("w1", "exit", t(100)).action == ACTION_CLOSED
    for s in range(110, 401, 10):
        assert store.record("w1", "exit", t(s)).action == ACTION_IGNORED_REPEAT
    assert len(store.sessions("w1")) == 1
    assert store.anomalies() == []


def test_real_gap_after_standing_logs_one_anomaly(store):
    store.record("w1", "entry", t(0))
    for s in range(10, 101, 10):
        store.record("w1", "entry", t(s))
    r = store.record("w1", "entry", t(200))
    assert r.action == ACTION_ENTRY_WHILE_OPEN
    assert [a["kind"] for a in store.anomalies("w1")] == [ACTION_ENTRY_WHILE_OPEN]


def test_entry_exit_entry_within_cooldown_opens_second_session(store):
    store.record("w1", "entry", t(0))
    store.record("w1", "exit", t(5))
    r = store.record("w1", "entry", t(10))
    assert r.action == ACTION_OPENED
    assert len(store.sessions("w1")) == 2


def test_repeated_exit_without_entry_logs_one_anomaly_per_gap(store):
    assert store.record("w1", "exit", t(0)).action == ACTION_NO_OPEN_SESSION
    assert store.record("w1", "exit", t(10)).action == ACTION_IGNORED_REPEAT
    assert store.record("w1", "exit", t(20)).action == ACTION_IGNORED_REPEAT
    assert len(store.anomalies("w1")) == 1
    assert store.record("w1", "exit", t(100)).action == ACTION_NO_OPEN_SESSION
    assert len(store.anomalies("w1")) == 2
    assert store.sessions() == []


def test_last_seen_persists_across_reopen(tmp_path):
    path = tmp_path / "seen.db"
    first = AttendanceStore(path, cooldown_seconds=30)
    first.record("w1", "entry", t(0))
    first.close()
    second = AttendanceStore(path, cooldown_seconds=30)
    assert second.record("w1", "entry", t(10)).action == ACTION_IGNORED_REPEAT
    assert second.anomalies() == []
    second.close()
