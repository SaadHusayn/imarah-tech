"""Roboflow Universe helpers. The API key comes from the RF_KEY environment variable.
Run on the VPS from ~/FYP:
  venv/bin/python bench/roboflow.py try    # run Roboflow's hosted models on our sample photos -> bench/out/rf_<project>.jpg
  venv/bin/python bench/roboflow.py fetch  # download the datasets (YOLO format) -> data/roboflow/<project>/
"""
import base64, io, json, os, sys, time, urllib.request, zipfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path.home() / "FYP"
KEY = os.environ["RF_KEY"]
TRY = [("cement_pabbles_sanddataset", 5), ("cement_bag_detection-izeat", 1), ("cement_bag_detection", 1), ("construction-materials-griy3", 1)]
FETCH = ["vigilantdatasder/cement_pabbles_sanddataset", "bricks10/timber_brick_log_rebar", "sush-lls0i/cement_bag_detection-izeat",
         "convr2022/construction-item", "weapon-detection-dqph4/construction_material_dataset",
         "lanwa-cement/bag-detection-son9k", "machine-a8twz/cement-bag-detection-ncncb", "balamurugans/cement_bag_detection-0e6yn", "cement-bags/bag-counter"]
SAMPLES = ["bag_0", "bag_1", "cement_0", "cement_1", "cement_2", "cement_3", "pile_0", "sacks_0", "sacks_1", "red_0", "bricks_0", "steel_2"]


def get(url):
    return json.load(urllib.request.urlopen(url + ("&" if "?" in url else "?") + "api_key=" + KEY, timeout=120))


def try_models():
    for project, version in TRY:
        tiles = []
        for name in SAMPLES:
            img = cv2.imread(str(ROOT / "data" / "material_samples" / f"{name}.jpg"))
            body = base64.b64encode(cv2.imencode(".jpg", img)[1].tobytes())
            req = urllib.request.Request(f"https://detect.roboflow.com/{project}/{version}?api_key={KEY}&confidence=30", data=body,
                                         headers={"Content-Type": "application/x-www-form-urlencoded"})
            preds = json.load(urllib.request.urlopen(req, timeout=120))["predictions"]
            counts = {}
            for p in preds:
                counts[p["class"]] = counts.get(p["class"], 0) + 1
                x1, y1, x2, y2 = int(p["x"] - p["width"] / 2), int(p["y"] - p["height"] / 2), int(p["x"] + p["width"] / 2), int(p["y"] + p["height"] / 2)
                cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), max(2, img.shape[1] // 400))
            cv2.putText(img, str(counts)[:60], (10, img.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX, img.shape[1] / 700, (0, 255, 255), max(2, img.shape[1] // 350))
            print(f"{project:32s} {name:10s} {counts}")
            tiles.append(cv2.resize(img, (400, 300)))
        cv2.imwrite(str(ROOT / "bench" / "out" / f"rf_{project}.jpg"), np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]), [cv2.IMWRITE_JPEG_QUALITY, 75])


def fetch():
    for slug in FETCH:
        dest = ROOT / "data" / "roboflow" / slug.split("/")[1]
        if not dest.exists():
            version = max(int(v["id"].split("/")[-1]) for v in get(f"https://api.roboflow.com/{slug}")["versions"])
            for _ in range(30):  # Roboflow builds the zip on first request; ask again until it is ready
                export = get(f"https://api.roboflow.com/{slug}/{version}/yolov8").get("export")
                if export:
                    break
                time.sleep(10)
            else:
                print(slug, "export never became ready, skipped")
                continue
            link = export["link"]
            zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(link, timeout=600).read())).extractall(dest)
        names = next(l for l in (dest / "data.yaml").read_text().splitlines() if l.startswith("names"))
        splits = {s: len(list((dest / s / "images").glob("*"))) for s in ("train", "valid", "test") if (dest / s / "images").exists()}
        print(f"{slug}\n   {names}\n   images: {splits}")


if __name__ == "__main__":
    {"try": try_models, "fetch": fetch}[sys.argv[1]]()
