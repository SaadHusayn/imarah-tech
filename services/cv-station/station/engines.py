"""Face engine factory: Ayaan's InsightFace (buffalo_l) or YuNet+SFace, or a fake for tests."""

import os
from dataclasses import dataclass

import numpy as np

from station import vendor  # noqa: F401  (sets sys.path for face_attendance)
from station.config import Settings


@dataclass(eq=False)
class FakeFace:
    vec: np.ndarray
    area: float = 1.0


class FakeEngine:
    """Test double: an image whose mean brightness is < 10 has no face; otherwise one face
    whose embedding is the image's mean colour. Two very different colours = two people."""

    model_name = "fake"

    def detect(self, image_bgr: np.ndarray) -> list[FakeFace]:
        if image_bgr.mean() < 10:
            return []
        if image_bgr.shape[1] >= 2 * image_bgr.shape[0]:  # very wide image = "two people"
            return [FakeFace(np.ones(3)), FakeFace(np.ones(3))]
        return [FakeFace(image_bgr.reshape(-1, 3).mean(axis=0).astype(np.float32))]

    def embed(self, image_bgr: np.ndarray, face: FakeFace) -> np.ndarray:
        return face.vec


def build_engine(s: Settings):  # type: ignore[no-untyped-def]
    if s.engine == "fake":
        return FakeEngine()
    if s.engine == "sface":
        from face_attendance.face_engine import FaceEngine

        engine = FaceEngine(s.sface_detector, s.sface_recognizer)
        engine.model_name = "sface"  # type: ignore[attr-defined]
        return engine
    from face_attendance.insightface_engine import InsightFaceEngine

    os.environ.setdefault("INSIGHTFACE_HOME", str(s.insightface_home))
    return InsightFaceEngine(root=s.insightface_home, det_size=s.det_size, det_thresh=0.5)
