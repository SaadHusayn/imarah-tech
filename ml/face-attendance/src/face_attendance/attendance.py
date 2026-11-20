"""Attendance sessions: entry/exit pairing, sliding repeat suppression, hours. SQLite, UTC."""
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

ENTRY = "entry"
EXIT = "exit"

OPEN = "OPEN"
CLOSED = "CLOSED"
INCOMPLETE = "INCOMPLETE"

ACTION_OPENED = "opened"
ACTION_CLOSED = "closed"
ACTION_IGNORED_REPEAT = "ignored_repeat"
ACTION_ENTRY_WHILE_OPEN = "entry_while_open"
ACTION_NO_OPEN_SESSION = "no_open_session"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id TEXT NOT NULL,
    entry_utc TEXT NOT NULL,
    exit_utc TEXT,
    status TEXT NOT NULL,
    duration_seconds REAL
);
CREATE INDEX IF NOT EXISTS idx_sessions_worker ON sessions (worker_id, status);
CREATE TABLE IF NOT EXISTS anomalies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    at_utc TEXT NOT NULL,
    detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_anomalies_worker ON anomalies (worker_id);
CREATE TABLE IF NOT EXISTS last_seen (
    worker_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    seen_utc TEXT NOT NULL,
    PRIMARY KEY (worker_id, mode)
);
"""


@dataclass(frozen=True)
class AttendanceResult:
    action: str
    session_id: int | None
    detail: str = ""


def _to_utc(value, name: str = "timestamp") -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError(f"{name} must be a timezone-aware datetime")
    return value.astimezone(timezone.utc)


def _fmt(value: datetime) -> str:
    return value.isoformat(timespec="microseconds")


def _parse(text: str) -> datetime:
    return datetime.fromisoformat(text)


def _check_worker(worker_id) -> str:
    if not isinstance(worker_id, str) or not worker_id.strip():
        raise ValueError("worker_id must be a non-empty string")
    return worker_id.strip()


def start_of_local_day_utc(now_utc: datetime, utc_offset_hours: float) -> datetime:
    """The UTC instant of the most recent local midnight (use as a day-end cutoff)."""
    now_utc = _to_utc(now_utc, "now_utc")
    local = now_utc.astimezone(timezone(timedelta(hours=utc_offset_hours)))
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(timezone.utc)


class AttendanceStore:
    """Opens and closes sessions from matched identities. Never sees faces.

    Repeat suppression is a SLIDING cooldown: every sighting of a worker at a camera
    mode refreshes a last-seen time. A repeat is ignored only while the gap since the
    last sighting is below the cooldown AND the earlier state still holds (an entry
    repeat needs an open session, an exit repeat needs no open session).
    """

    def __init__(self, db_path, cooldown_seconds: float):
        if not isinstance(cooldown_seconds, (int, float)) or cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must be a number >= 0")
        self._cooldown = timedelta(seconds=cooldown_seconds)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def _log_anomaly(self, worker_id: str, kind: str, at: datetime, detail: str) -> None:
        self._conn.execute(
            "INSERT INTO anomalies (worker_id, kind, at_utc, detail) VALUES (?, ?, ?, ?)",
            (worker_id, kind, _fmt(at), detail),
        )

    def _touch(self, worker_id: str, mode: str, at: datetime, seen) -> None:
        newest = at if (seen is None or at > seen) else seen
        self._conn.execute(
            "INSERT OR REPLACE INTO last_seen (worker_id, mode, seen_utc) VALUES (?, ?, ?)",
            (worker_id, mode, _fmt(newest)),
        )

    def record(self, worker_id: str, mode: str, at: datetime) -> AttendanceResult:
        """Record one MATCHED identity at one camera mode. unknown/uncertain never get here."""
        worker_id = _check_worker(worker_id)
        if mode not in (ENTRY, EXIT):
            raise ValueError("mode must be 'entry' or 'exit'")
        at = _to_utc(at, "at")

        with self._lock, self._conn:
            open_row = self._conn.execute(
                "SELECT id, entry_utc FROM sessions"
                " WHERE worker_id = ? AND status = ? ORDER BY id DESC LIMIT 1",
                (worker_id, OPEN),
            ).fetchone()
            seen_row = self._conn.execute(
                "SELECT seen_utc FROM last_seen WHERE worker_id = ? AND mode = ?",
                (worker_id, mode),
            ).fetchone()
            seen = _parse(seen_row["seen_utc"]) if seen_row else None
            within = seen is not None and (at - seen) < self._cooldown

            if mode == ENTRY:
                if open_row is None:
                    cur = self._conn.execute(
                        "INSERT INTO sessions (worker_id, entry_utc, status) VALUES (?, ?, ?)",
                        (worker_id, _fmt(at), OPEN),
                    )
                    self._touch(worker_id, mode, at, seen)
                    return AttendanceResult(ACTION_OPENED, int(cur.lastrowid))
                self._touch(worker_id, mode, at, seen)
                if within:
                    return AttendanceResult(ACTION_IGNORED_REPEAT, int(open_row["id"]))
                detail = f"entry while session {open_row['id']} already open"
                self._log_anomaly(worker_id, ACTION_ENTRY_WHILE_OPEN, at, detail)
                return AttendanceResult(ACTION_ENTRY_WHILE_OPEN, int(open_row["id"]), detail)

            if open_row is not None:
                entry = _parse(open_row["entry_utc"])
                if at < entry:
                    raise ValueError("exit is earlier than entry")
                duration = (at - entry).total_seconds()
                self._conn.execute(
                    "UPDATE sessions SET exit_utc = ?, status = ?, duration_seconds = ?"
                    " WHERE id = ?",
                    (_fmt(at), CLOSED, duration, open_row["id"]),
                )
                self._touch(worker_id, mode, at, seen)
                return AttendanceResult(ACTION_CLOSED, int(open_row["id"]))

            last = self._conn.execute(
                "SELECT id FROM sessions WHERE worker_id = ? AND status = ?"
                " ORDER BY exit_utc DESC LIMIT 1",
                (worker_id, CLOSED),
            ).fetchone()
            self._touch(worker_id, mode, at, seen)
            if within:
                return AttendanceResult(
                    ACTION_IGNORED_REPEAT, int(last["id"]) if last is not None else None
                )
            detail = "exit with no open session"
            self._log_anomaly(worker_id, ACTION_NO_OPEN_SESSION, at, detail)
            return AttendanceResult(ACTION_NO_OPEN_SESSION, None, detail)

    def mark_incomplete_before(self, cutoff: datetime) -> int:
        """Flag still-open sessions that started before cutoff as INCOMPLETE. No hours."""
        cutoff = _to_utc(cutoff, "cutoff")
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE sessions SET status = ? WHERE status = ? AND entry_utc < ?",
                (INCOMPLETE, OPEN, _fmt(cutoff)),
            )
            return int(cur.rowcount)

    def sessions(self, worker_id: str | None = None, status: str | None = None) -> list[dict]:
        sql = "SELECT * FROM sessions WHERE 1 = 1"
        params: list = []
        if worker_id is not None:
            sql += " AND worker_id = ?"
            params.append(_check_worker(worker_id))
        if status is not None:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY id"
        with self._lock:
            return [dict(row) for row in self._conn.execute(sql, params).fetchall()]

    def anomalies(self, worker_id: str | None = None) -> list[dict]:
        sql = "SELECT * FROM anomalies"
        params: list = []
        if worker_id is not None:
            sql += " WHERE worker_id = ?"
            params.append(_check_worker(worker_id))
        sql += " ORDER BY id"
        with self._lock:
            return [dict(row) for row in self._conn.execute(sql, params).fetchall()]

    def worker_seconds(self, worker_id: str, start: datetime, end: datetime) -> float:
        """Total seconds of CLOSED sessions whose entry is in [start, end)."""
        worker_id = _check_worker(worker_id)
        start, end = _to_utc(start, "start"), _to_utc(end, "end")
        with self._lock:
            row = self._conn.execute(
                "SELECT COALESCE(SUM(duration_seconds), 0) FROM sessions"
                " WHERE worker_id = ? AND status = ? AND entry_utc >= ? AND entry_utc < ?",
                (worker_id, CLOSED, _fmt(start), _fmt(end)),
            ).fetchone()
        return float(row[0])

    def close(self) -> None:
        with self._lock:
            self._conn.close()
