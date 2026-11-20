from pathlib import Path

import numpy as np
import pytest

from face_attendance.face_engine import FaceEngine, cosine_similarity

ROOT = Path(__file__).resolve().parent.parent
DETECTOR = ROOT / "models" / "face_detection_yunet_2023mar.onnx"
RECOGNIZER = ROOT / "models" / "face_recognition_sface_2021dec.onnx"

needs_models = pytest.mark.skipif(
    not (DETECTOR.is_file() and RECOGNIZER.is_file()),
    reason="model files missing; run scripts/download_models.py",
)


def test_cosine_identical():
    assert cosine_similarity([1, 2, 3], [1, 2, 3]) == pytest.approx(1.0)


def test_cosine_orthogonal():
    assert cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)


def test_cosine_opposite():
    assert cosine_similarity([1, 2], [-1, -2]) == pytest.approx(-1.0)


def test_cosine_zero_vector_raises():
    with pytest.raises(ValueError):
        cosine_similarity([0, 0], [1, 1])


def test_missing_model_raises():
    with pytest.raises(FileNotFoundError):
        FaceEngine("nope.onnx", "nope2.onnx")


@needs_models
def test_blank_image_has_no_faces():
    engine = FaceEngine(DETECTOR, RECOGNIZER)
    assert engine.detect(np.zeros((240, 320, 3), dtype=np.uint8)) == []


@needs_models
def test_grayscale_image_rejected():
    engine = FaceEngine(DETECTOR, RECOGNIZER)
    with pytest.raises(ValueError):
        engine.detect(np.zeros((10, 10), dtype=np.uint8))
