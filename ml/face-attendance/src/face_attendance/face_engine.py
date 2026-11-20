"""Face detection, alignment and embedding with OpenCV YuNet + SFace (CPU)."""
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass(eq=False)
class DetectedFace:
    """One detected face. `row` has 15 values: x, y, w, h, 5 landmarks (x, y), score."""

    row: np.ndarray

    @property
    def score(self) -> float:
        return float(self.row[14])

    @property
    def area(self) -> float:
        return float(self.row[2] * self.row[3])

    @property
    def box(self) -> tuple[int, int, int, int]:
        x, y, w, h = self.row[:4]
        return int(x), int(y), int(w), int(h)


def cosine_similarity(a, b) -> float:
    a = np.asarray(a, dtype=np.float32).ravel()
    b = np.asarray(b, dtype=np.float32).ravel()
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        raise ValueError("zero-length embedding")
    return float(np.dot(a, b) / denom)


class FaceEngine:
    """Detect faces (YuNet), align them and compute embeddings (SFace)."""

    def __init__(
        self,
        detector_path,
        recognizer_path,
        score_threshold: float = 0.9,
        nms_threshold: float = 0.3,
        top_k: int = 5000,
    ):
        for path in (detector_path, recognizer_path):
            if not Path(path).is_file():
                raise FileNotFoundError(f"Model file not found: {path}")
        self._detector = cv2.FaceDetectorYN.create(
            str(detector_path), "", (320, 320), score_threshold, nms_threshold, top_k
        )
        self._recognizer = cv2.FaceRecognizerSF.create(str(recognizer_path), "")

    def detect(self, image_bgr) -> list[DetectedFace]:
        if image_bgr is None or image_bgr.ndim != 3 or image_bgr.shape[2] != 3:
            raise ValueError("image must be a 3-channel BGR array")
        height, width = image_bgr.shape[:2]
        self._detector.setInputSize((width, height))
        _, faces = self._detector.detect(image_bgr)
        if faces is None:
            return []
        return [DetectedFace(row=row) for row in faces]

    @staticmethod
    def largest_face(faces: list[DetectedFace]):
        return max(faces, key=lambda f: f.area) if faces else None

    def embed(self, image_bgr, face: DetectedFace) -> np.ndarray:
        aligned = self._recognizer.alignCrop(image_bgr, face.row)
        feature = self._recognizer.feature(aligned)
        return feature.flatten().astype(np.float32)
