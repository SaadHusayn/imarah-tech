"""Try InsightFace buffalo_l on the three sample photos."""
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from insightface.app import FaceAnalysis

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "data" / "samples"
NAMES = ["a1.jpg", "a2.jpg", "b1.jpg"]

app = FaceAnalysis(
    name="buffalo_l",
    root=r"D:\fyp\insightface",
    providers=["CPUExecutionProvider"],
)
app.prepare(ctx_id=-1, det_size=(int(sys.argv[1]), int(sys.argv[1])) if len(sys.argv) > 1 else (640, 640))

embeddings = {}
for name in NAMES:
    image = cv2.imread(str(SAMPLES / name))
    if image is None:
        print(f"{name}: could not read image")
        continue
    t0 = time.perf_counter()
    faces = app.get(image)
    t1 = time.perf_counter()
    print(f"{name}: faces found: {len(faces)}, total {1000 * (t1 - t0):.0f} ms")
    if not faces:
        continue
    face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
    print(f"  det_score={face.det_score:.3f}, embedding length={len(face.normed_embedding)}")
    embeddings[name] = face.normed_embedding

for left, right, label in [
    ("a1.jpg", "a2.jpg", "same person"),
    ("a1.jpg", "b1.jpg", "different people"),
    ("a2.jpg", "b1.jpg", "different people"),
]:
    if left in embeddings and right in embeddings:
        sim = float(np.dot(embeddings[left], embeddings[right]))
        print(f"{left} vs {right} ({label}): cosine similarity {sim:.3f}")
    else:
        print(f"{left} vs {right}: skipped (no embedding)")

