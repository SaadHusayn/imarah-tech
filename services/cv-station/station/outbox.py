"""SQLite outbox: every attendance event is stored before sending (cv-spec §6.9)."""

import json
import logging
import sqlite3
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

from station.backend import AuthError, Backend

log = logging.getLogger("station.outbox")
RETENTION = timedelta(days=7)
MAX_BACKOFF = 300.0

_SCHEMA = """
CREATE TABLE IF NOT EXISTS outbox (
    event_id TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rejected (
    event_id TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    reason TEXT NOT NULL,
    at TEXT NOT NULL
);
"""


class Outbox:
    def __init__(self, path: Path | str):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def add(self, event: dict[str, Any]) -> None:
        now = datetime.now(UTC).isoformat()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO outbox (event_id, payload, created_at, next_attempt_at)"
                " VALUES (?, ?, ?, ?)",
                (event["event_id"], json.dumps(event), now, now),
            )

    def pending(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0])

    def _due(self, limit: int = 100) -> list[dict[str, Any]]:
        now = datetime.now(UTC).isoformat()
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload FROM outbox WHERE next_attempt_at <= ? ORDER BY created_at LIMIT ?",
                (now, limit),
            ).fetchall()
        return [json.loads(r[0]) for r in rows]

    def _remove(self, event_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM outbox WHERE event_id = ?", (event_id,))

    def _reject(self, event: dict[str, Any], reason: str) -> None:
        log.warning("event %s rejected by backend: %s", event["event_id"], reason)
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO rejected (event_id, payload, reason, at)"
                " VALUES (?, ?, ?, ?)",
                (event["event_id"], json.dumps(event), reason, datetime.now(UTC).isoformat()),
            )
            self._conn.execute("DELETE FROM outbox WHERE event_id = ?", (event["event_id"],))

    def _backoff(self, events: list[dict[str, Any]]) -> None:
        with self._lock, self._conn:
            for e in events:
                row = self._conn.execute(
                    "SELECT attempts FROM outbox WHERE event_id = ?", (e["event_id"],)
                ).fetchone()
                attempts = (row[0] if row else 0) + 1
                wait = min(MAX_BACKOFF, 2.0**attempts)
                at = (datetime.now(UTC) + timedelta(seconds=wait)).isoformat()
                self._conn.execute(
                    "UPDATE outbox SET attempts = ?, next_attempt_at = ? WHERE event_id = ?",
                    (attempts, at, e["event_id"]),
                )

    def purge_old(self) -> int:
        cutoff = (datetime.now(UTC) - RETENTION).isoformat()
        with self._lock, self._conn:
            return self._conn.execute("DELETE FROM outbox WHERE created_at < ?", (cutoff,)).rowcount

    def flush(self, backend: Backend) -> int:
        """Send due events once. Returns how many left the outbox. Raises AuthError on 401."""
        events = self._due()
        if not events:
            return 0
        try:
            r = backend.attendance_events(events)
        except httpx.HTTPError as exc:
            log.info(
                "backend unreachable (%s); %d event(s) kept", exc.__class__.__name__, len(events)
            )
            self._backoff(events)
            return 0
        if r.status_code == 401:
            self._backoff(events)
            raise AuthError(r.text)
        if r.status_code >= 500 or r.status_code == 429:
            self._backoff(events)
            return 0
        if r.status_code >= 400:  # bad payload: don't retry (spec §6.8)
            for e in events:
                self._reject(e, f"http_{r.status_code}")
            return len(events)
        by_id = {e["event_id"]: e for e in events}
        done = 0
        for res in r.json()["results"]:
            e = by_id.get(res["event_id"])
            if e is None:
                continue
            if res["status"] == "rejected":
                self._reject(e, res.get("reason") or "rejected")
            else:
                self._remove(res["event_id"])
            done += 1
        return done
