"""Try the face engine on three sample photos (a1, a2 = same person; b1 = other)."""
import sys
import time
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from face_attendance.face_engine import FaceEngine, cosine_similarity  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
NAMES = ["a1.jpg", "a2.jpg", "b1.jpg"]
MAX_SIDE = 1280


def load(path):
    image = cv2.imread(str(path))
    if image is None:
        return None
    h, w = image.shape[:2]
    scale = MAX_SIDE / max(h, w)
    if scale < 1.0:
        image = cv2.resize(
            image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA
        )
    return image


def main():
    engine = FaceEngine(
        ROOT / "models" / "face_detection_yunet_2023mar.onnx",
        ROOT / "models" / "face_recognition_sface_2021dec.onnx",
    )
    engine._detector.setScoreThreshold(float(sys.argv[1]) if len(sys.argv) > 1 else 0.9)
    embeddings = {}
    for name in NAMES:
        path = SAMPLES / name
        image = load(path)
        if image is None:
            print(f"{name}: could not read image at {path}")
            continue
        t0 = time.perf_counter()
        faces = engine.detect(image)
        t1 = time.perf_counter()
        print(
            f"{name}: image {image.shape[1]}x{image.shape[0]}, "
            f"faces found: {len(faces)}, detect {1000 * (t1 - t0):.0f} ms"
        )
        face = engine.largest_face(faces)
        if face is None:
            continue
        x, y, w, h = face.box
        t2 = time.perf_counter()
        embeddings[name] = engine.embed(image, face)
        t3 = time.perf_counter()
        print(
            f"  largest face: x={x} y={y} w={w} h={h}, "
            f"score={face.score:.3f}, embed {1000 * (t3 - t2):.0f} ms"
        )

    pairs = [
        ("a1.jpg", "a2.jpg", "same person"),
        ("a1.jpg", "b1.jpg", "different people"),
        ("a2.jpg", "b1.jpg", "different people"),
    ]
    for left, right, label in pairs:
        if left in embeddings and right in embeddings:
            sim = cosine_similarity(embeddings[left], embeddings[right])
            print(f"{left} vs {right} ({label}): cosine similarity {sim:.3f}")
        else:
            print(f"{left} vs {right}: skipped (no embedding)")


if __name__ == "__main__":
    main()

