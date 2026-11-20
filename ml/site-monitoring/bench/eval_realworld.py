"""Real-world test: photos from Wikimedia Commons that no model here was trained on.
Run on the VPS from ~/FYP:
  venv/bin/python bench/eval_realworld.py fetch   # download photos -> data/realworld/<expected>__<n>.jpg
  venv/bin/python bench/eval_realworld.py run     # trained YOLO vs OWLv2 on materials, PPE pipeline on worker photos
Outputs land in bench/out/: realworld.json, val_per_class.json, rw_<expected>.jpg (trained model alone on top, the app's combined detector below), rw_ppe.jpg
"""
import hashlib, json, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path.home() / "FYP"
RW, OUT = ROOT / "data" / "realworld", ROOT / "bench" / "out"
UA = {"User-Agent": "material-bench/0.1 (student research script)"}
QUERIES = {  # expected content -> (search phrases, how many photos)
    "cement bag": (["cement bags", "sacks of cement stacked", "cement bag pallet"], 10),
    "brick": (["stack of bricks building site", "bricks pallet", "pile of bricks"], 10),
    "sand": (["sand pile building site", "heap of sand construction"], 8),
    "gravel": (["gravel pile", "aggregate stockpile gravel"], 8),
    "rebar": (["rebar bundles", "reinforcing bars construction site steel"], 8),
    "nothing": (["empty parking lot asphalt", "empty room interior floor", "lawn grass field"], 8),
    "ppe": (["construction workers hard hats", "construction worker building site", "bricklayer working", "road workers high visibility"], 12),
}
CLASSES = ["cement bag", "brick", "rebar", "sand", "gravel"]
# Hand-picked after looking at every download: the search returns a lot of junk (decorative tiles for "brick", archive
# photos for "sand"). rw = data/realworld (file "<label>__<n>.jpg"), ms = data/material_samples (earlier test photos).
# Dropped on a second look at the result sheets: ms/red_3 (a red sculpture), ms/steel_0 (a steel-frame building),
# ms/steel_1 (a line drawing), ms/steel_3 (an archive photo of a mill).
# group -> (classes that count as finding it, photos)
CURATED = {
    "cement bag": ({"cement bag"}, ["rw/cement bag__2", "rw/cement bag__3", "rw/cement bag__5", "rw/cement bag__7", "rw/cement bag__8",
                                    "ms/cement_0", "ms/cement_1", "ms/cement_2", "ms/bag_0", "ms/pile_0", "ms/sacks_0", "ms/sacks_1"]),
    "brick": ({"brick"}, ["rw/brick__3", "ms/bricks_0", "ms/bricks_1", "ms/red_0", "ms/red_1", "ms/red_2", "ms/pile_1"]),
    "rebar": ({"rebar"}, ["rw/rebar__1", "rw/rebar__2", "rw/rebar__4", "rw/rebar__7", "ms/rebar_0"]),
    "sand or gravel pile": ({"sand", "gravel"}, ["rw/gravel__2", "rw/gravel__3", "rw/gravel__4", "rw/brick__1", "ms/sand_0", "ms/sand_1"]),
    "nothing": (set(), ["rw/nothing__0", "rw/nothing__1", "rw/nothing__2", "rw/nothing__3", "rw/nothing__4", "rw/nothing__5", "rw/nothing__6",
                        "ms/empty_0", "ms/empty_1", "ms/empty_2", "ms/bare_0", "ms/bare_1", "ms/bare_2", "ms/asphalt_0", "ms/asphalt_1"]),
}
DIRS = {"rw": RW, "ms": ROOT / "data" / "material_samples"}
OWL_NAMES = {"cement bags": "cement bag", "bricks": "brick", "steel rebar": "rebar", "sand": "sand", "gravel": "gravel"}  # OWLv2 prompt name -> our class


def fetch():
    RW.mkdir(parents=True, exist_ok=True)
    seen = {hashlib.md5(p.read_bytes()).hexdigest() for d in (RW, ROOT / "data" / "material_samples") for p in d.glob("*.jpg")}  # skip photos used before
    for expected, (phrases, want) in QUERIES.items():
        n = len(list(RW.glob(f"{expected}__*.jpg")))
        for phrase in phrases:
            url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
                "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 20,
                "gsrsearch": phrase + " filetype:bitmap", "prop": "imageinfo", "iiprop": "url|mime", "iiurlwidth": 1280})
            pages = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30)).get("query", {}).get("pages", {})
            for p in sorted(pages.values(), key=lambda p: p.get("index", 0)):
                info = p["imageinfo"][0]
                if n >= want or info.get("mime") != "image/jpeg":
                    continue
                time.sleep(3)  # Commons rate-limits with HTTP 429
                try:
                    data = urllib.request.urlopen(urllib.request.Request(info["thumburl"], headers=UA), timeout=60).read()
                except OSError as e:
                    print("skipped", p.get("title"), e)
                    continue
                digest = hashlib.md5(data).hexdigest()
                if digest not in seen:
                    seen.add(digest)
                    (RW / f"{expected}__{n}.jpg").write_bytes(data)
                    n += 1
        print(expected, n)


def run():
    import cv2
    import numpy as np
    from PIL import Image
    from fastapi.testclient import TestClient
    from ultralytics import YOLO
    sys.path.insert(0, str(ROOT / "app"))
    import app

    best = ROOT / "runs" / "materials" / "weights" / "best.pt"
    trained = YOLO(best)

    # 1) held-out validation photos (same sources as the training data), per class
    m = trained.val(data=str(ROOT / "data" / "materials" / "data.yaml"), imgsz=800, batch=8, device=0, plots=False, verbose=False)
    per_class = [{"class": trained.names[c], "precision": float(m.box.p[i]), "recall": float(m.box.r[i]), "mAP50": float(m.box.ap50[i]), "mAP50_95": float(m.box.ap[i])}
                 for i, c in enumerate(m.box.ap_class_index)]
    (OUT / "val_per_class.json").write_text(json.dumps({"all": {"precision": float(m.box.mp), "recall": float(m.box.mr), "mAP50": float(m.box.map50), "mAP50_95": float(m.box.map)},
                                                        "classes": per_class}, indent=1))
    print(json.dumps(per_class, indent=1))

    def tile(img, dets, title):
        img = img.copy()
        s = max(img.shape[:2]) / 640
        for box, label in dets:
            x1, y1, x2, y2 = map(int, box)
            cv2.rectangle(img, (x1, y1), (x2, y2), (60, 220, 60), max(2, int(2 * s)))
        img = cv2.resize(img, (400, 300))
        cv2.rectangle(img, (0, 0), (400, 22), (0, 0, 0), -1)
        cv2.putText(img, title[:52], (5, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        return img

    # 2) real-world material photos: trained YOLO vs OWLv2
    rows = []
    for expected, (accept, photos) in CURATED.items():
        top, bottom = [], []
        for path in [DIRS[ph.split("/")[0]] / (ph.split("/")[1] + ".jpg") for ph in photos]:
            bgr, pil = cv2.imread(str(path)), Image.open(path).convert("RGB")
            t = time.perf_counter()
            r = trained.predict(str(path), conf=0.3, imgsz=800, device=0, verbose=False, max_det=1000)[0]
            t_ms = 1000 * (time.perf_counter() - t)
            t_dets = [(b, r.names[int(c)]) for b, c in zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist())]
            t = time.perf_counter()
            o_dets = [(d["box"], OWL_NAMES[d["label"]]) for d in app.detect_owl(pil, list(OWL_NAMES))]
            o_ms = 1000 * (time.perf_counter() - t)
            # the detector the app actually uses: both of the above merged, with per-class confidence floors (app.detect_items)
            c_dets = [(d["box"], OWL_NAMES[d["label"]]) for d in app.detect_items(pil, app.DEFAULT_MATERIALS) if d["label"] in OWL_NAMES]
            count = lambda dets: {c: sum(l == c for _, l in dets) for c in CLASSES if any(l == c for _, l in dets)}
            rows.append({"image": path.name, "expected": expected, "accept": sorted(accept), "trained": count(t_dets), "owlv2": count(o_dets), "combined": count(c_dets),
                         "trained_ms": round(t_ms), "owlv2_ms": round(o_ms)})
            print(rows[-1])
            top.append(tile(bgr, t_dets, f"trained: {count(t_dets)}"))
            bottom.append(tile(bgr, c_dets, f"combined: {count(c_dets)}"))
        if top:
            pad = [np.zeros_like(top[0])] * (-len(top) % 4)
            grid = lambda ts: np.vstack([np.hstack((ts + pad)[i:i + 4]) for i in range(0, len(ts + pad), 4)])
            cv2.imwrite(str(OUT / f"rw_{expected.replace(' ', '_')}.jpg"), np.vstack([grid(top), np.full((8, 1600, 3), 255, np.uint8), grid(bottom)]), [cv2.IMWRITE_JPEG_QUALITY, 78])
    (OUT / "realworld.json").write_text(json.dumps(rows, indent=1))

    # 3) real-world worker photos through the actual /api/ppe endpoint
    client, tiles, ppe_rows = TestClient(app.app), [], []
    for path in sorted(RW.glob("ppe__*.jpg"), key=lambda p: int(p.stem.split("__")[1])):
        d = client.post("/api/ppe", files={"image": (path.name, path.read_bytes(), "image/jpeg")}).json()
        img = cv2.imread(str(path))
        s = max(img.shape[:2]) / 640
        for p in d["people"]:
            color = (150, 150, 150) if p["too_far"] else (60, 60, 255) if p["missing"] else (60, 220, 60)
            x1, y1, x2, y2 = p["box"]
            cv2.rectangle(img, (x1, y1), (x2, y2), color, max(2, int(3 * s)))
            cv2.putText(img, "far" if p["too_far"] else ("NO " + ",".join(p["missing"]) if p["missing"] else "OK"), (x1, max(int(22 * s), y1 + int(22 * s))), cv2.FONT_HERSHEY_SIMPLEX, 0.7 * s, color, max(2, int(2 * s)))
        ppe_rows.append({"image": path.name, **d["counts"]})
        print(ppe_rows[-1])
        tiles.append(cv2.resize(img, (400, 300)))
    if tiles:
        tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 4)
        cv2.imwrite(str(OUT / "rw_ppe.jpg"), np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]), [cv2.IMWRITE_JPEG_QUALITY, 80])
    (OUT / "realworld_ppe.json").write_text(json.dumps(ppe_rows, indent=1))


def extra():
    """Follow-ups: (a) the trained material model's confidence per photo, to pick its threshold;
    (b) the three best safety-gear models on the real-world worker photos."""
    from ultralytics import YOLO
    sys.path[:0] = [str(ROOT / "app"), str(ROOT / "bench")]
    from bench_ppe import shared_name
    from logic import ppe_report

    trained, rows = YOLO(ROOT / "runs" / "materials" / "weights" / "best.pt"), []
    for expected, (accept, photos) in CURATED.items():
        for ph in photos:
            path = DIRS[ph.split("/")[0]] / (ph.split("/")[1] + ".jpg")
            r = trained.predict(str(path), conf=0.1, imgsz=800, device=0, verbose=False, max_det=1000)[0]
            conf = {}
            for c, s in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist()):
                conf.setdefault(r.names[int(c)], []).append(round(s, 3))
            rows.append({"image": path.name, "expected": expected, "accept": sorted(accept), "conf": {k: sorted(v, reverse=True)[:40] for k, v in conf.items()}})
    (OUT / "realworld_conf.json").write_text(json.dumps(rows))

    out = {}
    for name, pt in {"melihuzunoglu YOLO11n (in use)": "ppe/melihuzunoglu__ppe-detection/best.pt", "killuminati1 YOLOv8s": "ppe/killuminati1__construction-ppe-yolov8/best.pt",
                     "leeyunjai YOLO11s": "ppe/leeyunjai__yolo11-ppe/ppe-11s.pt"}.items():
        model, per = YOLO(ROOT / "models" / pt), []
        for path in sorted(RW.glob("ppe__*.jpg"), key=lambda p: int(p.stem.split("__")[1])):
            r = model.predict(str(path), conf=0.3, imgsz=640, device=0, verbose=False)[0]
            dets = [{"label": shared_name(r.names[int(c)]), "box": b, "conf": s} for b, s, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist())
                    if shared_name(r.names[int(c)]) in ("person", "helmet", "vest")]
            people = [p for p in ppe_report(dets, min_height=60 * max(r.orig_shape) / 640) if not p["too_far"]]
            per.append({"image": path.name, "people": len(people), "helmet": sum(p["helmet"] for p in people), "vest": sum(p["vest"] for p in people)})
        out[name] = per
        print(name, [(p["people"], p["helmet"], p["vest"]) for p in per])
    (OUT / "realworld_ppe_models.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"fetch": fetch, "run": run, "extra": extra}[sys.argv[1]]()
