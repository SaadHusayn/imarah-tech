import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from face_attendance.insightface_engine import InsightFaceEngine

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("INSIGHTFACE_HOME") or ROOT / "models" / "insightface")
SAMPLE = ROOT / "data" / "samples" / "a1.jpg"

needs_pack = pytest.mark.skipif(
    not (HOME / "models" / "buffalo_l").is_dir(),
    reason="buffalo_l not found; set INSIGHTFACE_HOME",
)


def test_missing_pack_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        InsightFaceEngine(root=tmp_path)


@needs_pack
def test_blank_image_has_no_faces():
    engine = InsightFaceEngine(root=HOME, det_size=320)
    assert engine.detect(np.zeros((240, 320, 3), dtype=np.uint8)) == []


@needs_pack
def test_grayscale_image_rejected():
    engine = InsightFaceEngine(root=HOME, det_size=320)
    with pytest.raises(ValueError):
        engine.detect(np.zeros((10, 10), dtype=np.uint8))


@needs_pack
@pytest.mark.skipif(not SAMPLE.is_file(), reason="data/samples/a1.jpg missing")
def test_embedding_is_512_and_unit_norm():
    engine = InsightFaceEngine(root=HOME, det_size=320)
    image = cv2.imread(str(SAMPLE))
    face = engine.largest_face(engine.detect(image))
    assert face is not None
    vec = engine.embed(image, face)
    assert vec.shape == (512,)
    assert vec.dtype == np.float32
    assert float(np.linalg.norm(vec)) == pytest.approx(1.0, abs=1e-3)

@needs_pack
def test_only_detection_and_recognition_loaded():
    engine = InsightFaceEngine(root=HOME, det_size=320)
    assert sorted(engine._app.models.keys()) == ["detection", "recognition"]
