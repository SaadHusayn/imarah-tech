"""Safety gear: YOLOv8s (11M params) from huggingface.co/killuminati1/construction-ppe-yolov8.

It tied the smaller melihuzunoglu YOLO11n on the benchmark but found more workers and hi-vis jackets
on real-world photos (docs/evaluation.pdf). Its No-Helmet / No-Vest classes are unused, see logic.ppe_report.
"""

from pathlib import Path

from PIL import Image
from ultralytics import YOLO

from site_monitoring import MODELS_DIR
from site_monitoring.logic import ppe_report
from site_monitoring.runtime import DEVICE, LOCK

NAMES = {"Worker": "person", "Hard_hat": "helmet", "Vest": "vest"}


class PpeModel:
    def __init__(self, weights: Path | str = MODELS_DIR / "ppe_yolov8s.pt", conf: float = 0.3, imgsz: int = 640):
        self.model = YOLO(str(weights))
        self.conf, self.imgsz = conf, imgsz

    def detect(self, img: Image.Image) -> list[dict]:
        """[{"label": "person"|"helmet"|"vest", "box": [x1, y1, x2, y2] pixels, "conf"}]"""
        with LOCK:
            r = self.model.predict(img, conf=self.conf, imgsz=self.imgsz, device=DEVICE, verbose=False)[0]
        return [{"label": NAMES[r.names[int(c)]], "box": [round(v) for v in box], "conf": round(conf, 2)}
                for box, conf, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist())
                if r.names[int(c)] in NAMES]

    def analyze(self, img: Image.Image) -> dict:
        """Who is in the frame and which gear each person is missing. Boxes are pixels of the image."""
        dets = self.detect(img)
        # shortcut: "60 px tall at the model's 640 px input" comes from one warehouse photo; tune it on real site footage
        people = ppe_report(dets, min_height=60 * max(img.size) / 640)
        violations, too_far = sum(bool(p["missing"]) for p in people), sum(p["too_far"] for p in people)
        return {"people": people, "gear": [d for d in dets if d["label"] != "person"],
                "counts": {"people": len(people), "compliant": len(people) - violations - too_far,
                           "violations": violations, "too_far": too_far}}
