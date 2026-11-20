"""Face detection and embedding with InsightFace (buffalo_l by default), CPU."""
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

MODEL_NAME = "buffalo_l"


@dataclass(eq=False)
class InsightDetectedFace:
    """One detected face; wraps the InsightFace face object."""

    face: object

    @property
    def score(self) -> float:
        return float(self.face.det_score)

    @property
    def box(self) -> tuple[int, int, int, int]:
        x1, y1, x2, y2 = self.face.bbox
        return int(x1), int(y1), int(x2 - x1), int(y2 - y1)

    @property
    def area(self) -> float:
        _, _, w, h = self.box
        return float(w * h)


class InsightFaceEngine:
    """Detect faces and compute 512-d embeddings with an InsightFace model pack."""

    model_name = MODEL_NAME

    def __init__(
        self,
        root=None,
        pack: str = MODEL_NAME,
        det_size: int = 640,
        det_thresh: float = 0.5,
    ):
        default_root = Path(__file__).resolve().parent.parent.parent / "models" / "insightface"
        root = Path(root or os.environ.get("INSIGHTFACE_HOME") or default_root)
        pack_dir = root / "models" / pack
        if not pack_dir.is_dir():
            raise FileNotFoundError(f"InsightFace model pack not found: {pack_dir}")
        from insightface.app import FaceAnalysis

        self.model_name = pack
        self._app = FaceAnalysis(
            name=pack,
            root=str(root),
            allowed_modules=["detection", "recognition"],
            providers=["CPUExecutionProvider"],
        )
        self._app.prepare(ctx_id=-1, det_size=(det_size, det_size), det_thresh=det_thresh)

    def detect(self, image_bgr) -> list[InsightDetectedFace]:
        if image_bgr is None or image_bgr.ndim != 3 or image_bgr.shape[2] != 3:
            raise ValueError("image must be a 3-channel BGR array")
        return [InsightDetectedFace(face=f) for f in self._app.get(image_bgr)]

    @staticmethod
    def largest_face(faces):
        return max(faces, key=lambda f: f.area) if faces else None

    def embed(self, image_bgr, face: InsightDetectedFace) -> np.ndarray:
        embedding = face.face.normed_embedding
        if embedding is None:
            raise ValueError("face has no embedding")
        return np.asarray(embedding, dtype=np.float32).copy()
