"""Download pretrained face models into models/ and print SHA-256 hashes."""
import hashlib
import sys
import urllib.request
from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"

MODELS = [
    {
        "name": "face_detection_yunet_2023mar.onnx",
        "url": "https://github.com/opencv/opencv_zoo/raw/fd2da740ebc6d0fe489d86cb55133148978cd82e/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "mirror_sha256": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    },
    {
        "name": "face_recognition_sface_2021dec.onnx",
        "url": "https://media.githubusercontent.com/media/opencv/opencv_zoo/47534e27c9851bb1128ccc0102f1145e27f23f98/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "mirror_sha256": "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    },
]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    MODELS_DIR.mkdir(exist_ok=True)
    status = 0
    for model in MODELS:
        target = MODELS_DIR / model["name"]
        if target.exists():
            print(f"{model['name']}: already present, skipping download")
        else:
            print(f"{model['name']}: downloading...")
            tmp = target.with_suffix(".part")
            try:
                urllib.request.urlretrieve(model["url"], tmp)
            except Exception as exc:
                print(f"  FAILED: {exc}")
                status = 1
                continue
            tmp.replace(target)
        digest = sha256_of(target)
        size = target.stat().st_size
        match = "MATCHES mirror hash" if digest == model["mirror_sha256"] else "DIFFERS from mirror hash (investigate)"
        print(f"  size: {size} bytes")
        print(f"  sha256: {digest}")
        print(f"  {match}")
        if digest != model["mirror_sha256"]:
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
