"""SQLite store for face templates (embeddings) keyed by worker_id."""
import sqlite3
import threading
from datetime import datetime, timezone

import numpy as np

_SCHEMA = """
CREATE TABLE IF NOT EXISTS templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id TEXT NOT NULL,
    model TEXT NOT NULL,
    dim INTEGER NOT NULL,
    embedding BLOB NOT NULL,
    created_at_utc TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_templates_worker ON templates (worker_id);
CREATE INDEX IF NOT EXISTS idx_templates_model ON templates (model);
"""


def _check_text(value, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _check_embedding(embedding) -> np.ndarray:
    arr = np.asarray(embedding, dtype=np.float32)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("embedding must be a non-empty 1-D vector")
    if not np.all(np.isfinite(arr)):
        raise ValueError("embedding contains NaN or infinity")
    if float(np.linalg.norm(arr)) == 0.0:
        raise ValueError("embedding has zero length")
    return arr


class EnrollmentStore:
    """Stores several templates per worker, tagged with the model that made them."""

    def __init__(self, db_path):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def add_template(self, worker_id: str, model: str, embedding) -> int:
        worker_id = _check_text(worker_id, "worker_id")
        model = _check_text(model, "model")
        arr = _check_embedding(embedding)
        created = datetime.now(timezone.utc).isoformat()
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO templates (worker_id, model, dim, embedding, created_at_utc)"
                " VALUES (?, ?, ?, ?, ?)",
                (worker_id, model, int(arr.size), arr.tobytes(), created),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def templates_for(self, worker_id: str, model: str | None = None) -> list[np.ndarray]:
        worker_id = _check_text(worker_id, "worker_id")
        sql = "SELECT embedding FROM templates WHERE worker_id = ?"
        params: list = [worker_id]
        if model is not None:
            sql += " AND model = ?"
            params.append(_check_text(model, "model"))
        sql += " ORDER BY id"
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [np.frombuffer(row[0], dtype=np.float32).copy() for row in rows]

    def gallery(self, model: str) -> list[tuple[str, np.ndarray]]:
        """All (worker_id, embedding) pairs made by one model."""
        model = _check_text(model, "model")
        with self._lock:
            rows = self._conn.execute(
                "SELECT worker_id, embedding FROM templates WHERE model = ? ORDER BY id",
                (model,),
            ).fetchall()
        return [(w, np.frombuffer(b, dtype=np.float32).copy()) for w, b in rows]

    def worker_ids(self) -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT DISTINCT worker_id FROM templates ORDER BY worker_id"
            ).fetchall()
        return [row[0] for row in rows]

    def count(self, worker_id: str) -> int:
        worker_id = _check_text(worker_id, "worker_id")
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) FROM templates WHERE worker_id = ?", (worker_id,)
            ).fetchone()
        return int(row[0])

    def delete_worker(self, worker_id: str) -> int:
        """Delete all templates of a worker. Returns how many were removed."""
        worker_id = _check_text(worker_id, "worker_id")
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM templates WHERE worker_id = ?", (worker_id,)
            )
            self._conn.commit()
            return int(cur.rowcount)

    def close(self) -> None:
        with self._lock:
            self._conn.close()
