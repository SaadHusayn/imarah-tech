"""Tiny IoU tracker: gives each person box a track id that lasts across frames (cv-spec S2).

Greedy matching on IoU, largest overlap first. At 1-2 fps a person moves little between
frames, which is all this needs; a track unseen for `max_age` seconds is dropped.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any


def iou(a: list[int], b: list[int]) -> float:
    inter = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


@dataclass
class Track:
    id: int
    box: list[int]
    last_seen: datetime
    data: dict[str, Any] = field(default_factory=dict)


class IouTracker:
    def __init__(self, min_iou: float = 0.3, max_age_seconds: float = 3.0):
        self.min_iou = min_iou
        self.max_age = timedelta(seconds=max_age_seconds)
        self.tracks: dict[int, Track] = {}
        self._next = 1

    def update(self, boxes: list[list[int]], now: datetime) -> list[Track]:
        """Returns one track per box, in the same order."""
        self.tracks = {k: t for k, t in self.tracks.items() if now - t.last_seen <= self.max_age}
        pairs = sorted(
            (
                (iou(t.box, b), tid, i)
                for tid, t in self.tracks.items()
                for i, b in enumerate(boxes)
            ),
            reverse=True,
        )
        out: dict[int, Track] = {}
        used: set[int] = set()
        for score, tid, i in pairs:
            if score < self.min_iou:
                break
            if tid in used or i in out:
                continue
            used.add(tid)
            out[i] = self.tracks[tid]
        for i, b in enumerate(boxes):
            if i not in out:
                out[i] = self.tracks[self._next] = Track(self._next, b, now)
                self._next += 1
            out[i].box, out[i].last_seen = b, now
        return [out[i] for i in range(len(boxes))]
