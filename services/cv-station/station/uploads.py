"""SQLite queue for multipart events (safety violations, material observations).

Like the attendance outbox (cv-spec §6.9): stored before sending, retried with backoff while
the backend is unreachable, dropped to `rejected` on a 4xx, kept 7 days at most.
"""

import json
import logging
import sqlite3
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

from station.backend import AuthError, Backend

log = logging.getLogger("station.uploads")
RETENTION = timedelta(days=7)
MAX_BACKOFF = 300.0
PATHS = {"safety": "/safety-events", "materials": "/material-observations"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS uploads (
    event_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL,
    snapshot BLOB,
    created_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rejected_uploads (
    event_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL,
    reason TEXT NOT NULL,
    at TEXT NOT NULL
);
"""


class UploadQueue:
    def __init__(self, path: Path | str):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def add(self, kind: str, event: dict[str, Any], snapshot: bytes | None) -> None:
        assert kind in PATHS
        now = datetime.now(UTC).isoformat()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO uploads"
                " (event_id, kind, payload, snapshot, created_at, next_attempt_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (event["event_id"], kind, json.dumps(event), snapshot, now, now),
            )

    def pending(self, kind: str | None = None) -> int:
        q, args = "SELECT COUNT(*) FROM uploads", ()
        if kind:
            q, args = q + " WHERE kind = ?", (kind,)  # type: ignore[assignment]
        with self._lock:
            return int(self._conn.execute(q, args).fetchone()[0])

    def _due(self, limit: int) -> list[tuple[str, str, str, bytes | None]]:
        now = datetime.now(UTC).isoformat()
        with self._lock:
            return list(
                self._conn.execute(
                    "SELECT event_id, kind, payload, snapshot FROM uploads"
                    " WHERE next_attempt_at <= ? ORDER BY created_at LIMIT ?",
                    (now, limit),
                ).fetchall()
            )

    def _remove(self, event_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM uploads WHERE event_id = ?", (event_id,))

    def _reject(self, event_id: str, kind: str, payload: str, reason: str) -> None:
        log.warning("%s event %s rejected by backend: %s", kind, event_id, reason)
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO rejected_uploads VALUES (?, ?, ?, ?, ?)",
                (event_id, kind, payload, reason[:500], datetime.now(UTC).isoformat()),
            )
            self._conn.execute("DELETE FROM uploads WHERE event_id = ?", (event_id,))

    def _backoff(self, event_id: str) -> None:
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT attempts FROM uploads WHERE event_id = ?", (event_id,)
            ).fetchone()
            attempts = (row[0] if row else 0) + 1
            at = datetime.now(UTC) + timedelta(seconds=min(MAX_BACKOFF, 2.0**attempts))
            self._conn.execute(
                "UPDATE uploads SET attempts = ?, next_attempt_at = ? WHERE event_id = ?",
                (attempts, at.isoformat(), event_id),
            )

    def purge_old(self) -> int:
        cutoff = (datetime.now(UTC) - RETENTION).isoformat()
        with self._lock, self._conn:
            return self._conn.execute(
                "DELETE FROM uploads WHERE created_at < ?", (cutoff,)
            ).rowcount

    def flush(self, backend: Backend, limit: int = 10) -> int:
        """Send due events, one request each. Returns how many left the queue."""
        done = 0
        for event_id, kind, payload, snapshot in self._due(limit):
            try:
                r = backend.post_event(PATHS[kind], payload, snapshot)
            except httpx.HTTPError as exc:
                log.info("backend unreachable (%s); %s event kept", exc.__class__.__name__, kind)
                self._backoff(event_id)
                break
            if r.status_code == 401:
                self._backoff(event_id)
                raise AuthError(r.text)
            if r.status_code >= 500 or r.status_code == 429:
                self._backoff(event_id)
                break
            if r.status_code >= 400:
                self._reject(event_id, kind, payload, f"http_{r.status_code}: {r.text}")
            else:
                self._remove(event_id)
            done += 1
        return done
