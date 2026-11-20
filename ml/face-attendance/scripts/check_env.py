"""Environment check: Python, packages, OpenCV pin, model files. No network."""
import hashlib
import os
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = [
    "numpy", "opencv-python", "opencv-python-headless", "onnxruntime",
    "insightface", "fastapi", "pytest",
]
problems = []


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


print(f"python {sys.version.split()[0]} ({sys.executable})")
print()
versions = {}
for name in PACKAGES:
    try:
        versions[name] = metadata.version(name)
    except metadata.PackageNotFoundError:
        versions[name] = None
    print(f"{name:24s} {versions[name] or 'not installed'}")

print()
try:
    import cv2

    print(f"cv2 imports as version {cv2.__version__}")
    if not cv2.__version__.startswith("4."):
        problems.append("cv2 is not 4.x (pin is 4.14.0.94)")
except Exception as exc:  # noqa: BLE001
    problems.append(f"cannot import cv2: {exc}")
if versions["opencv-python"] and versions["opencv-python-headless"]:
    problems.append(
        "both opencv-python and opencv-python-headless are installed; "
        "uninstall both, then install only one pinned 4.14.0.94"
    )

print()
for fname in ("face_detection_yunet_2023mar.onnx", "face_recognition_sface_2021dec.onnx"):
    path = ROOT / "models" / fname
    if path.is_file():
        print(f"{fname}: {path.stat().st_size / 1e6:.1f} MB")
        print(f"  sha256 {sha256(path)}")
    else:
        print(f"{fname}: MISSING (expected at {path})")
        problems.append(f"missing {path}")

home = Path(os.environ.get("INSIGHTFACE_HOME") or ROOT / "models" / "insightface")
pack = home / "models" / "buffalo_l"
print(f"\nINSIGHTFACE_HOME -> {home}")
if pack.is_dir():
    for f in sorted(pack.glob("*.onnx")):
        print(f"  {f.name}: {f.stat().st_size / 1e6:.1f} MB")
else:
    print(f"  buffalo_l folder MISSING (expected at {pack})")
    problems.append(f"missing {pack}")

print()
if problems:
    print("PROBLEMS:")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("environment looks complete")
