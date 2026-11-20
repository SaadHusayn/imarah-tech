"""Try open-vocabulary YOLOE (text prompts, no training) on real construction-material photos.
Run on the VPS:  cd ~/FYP/models && ../venv/bin/python ../bench/bench_materials.py
Photos come from Wikimedia Commons; annotated results land in ~/FYP/bench/out/<model>/.
"""
import json, time, urllib.parse, urllib.request
from pathlib import Path

import torch
from ultralytics import YOLOE

ROOT = Path.home() / "FYP"
SAMPLES = ROOT / "data" / "material_samples"
QUERIES = ["cement bags stacked", "bricks pallet construction", "rebar bundle construction site",
           "sand pile construction site", "concrete blocks stack"]
PROMPTS = ["cement bag", "brick", "concrete block", "steel rebar", "pile of sand"]
MODELS = ["yoloe-26s-seg.pt", "yoloe-26m-seg.pt", "yoloe-11s-seg.pt"]
UA = {"User-Agent": "material-bench/0.1 (student research script)"}


def fetch_samples(per_query=4):
    SAMPLES.mkdir(parents=True, exist_ok=True)
    for q in QUERIES:
        url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": per_query * 2,
            "gsrsearch": q + " filetype:bitmap", "prop": "imageinfo", "iiprop": "url|mime", "iiurlwidth": 1280})
        pages = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30)).get("query", {}).get("pages", {})
        n = 0
        for p in sorted(pages.values(), key=lambda p: p.get("index", 0)):
            info = p["imageinfo"][0]
            if info.get("mime") != "image/jpeg" or n >= per_query:
                continue
            dest = SAMPLES / f"{q.split()[0]}_{n}.jpg"
            if not dest.exists():
                time.sleep(3)  # be polite to Commons (it rate-limits with HTTP 429)
                try:
                    dest.write_bytes(urllib.request.urlopen(urllib.request.Request(info["thumburl"], headers=UA), timeout=60).read())
                except OSError as e:
                    print("skipped", dest.name, e)
                    continue
            n += 1


def main():
    if not list(SAMPLES.glob("*.jpg")) if SAMPLES.exists() else True:
        fetch_samples()
    imgs = sorted(SAMPLES.glob("*.jpg"))
    print(len(imgs), "sample images")
    rows = []
    for name in MODELS:
        model = YOLOE(name)
        model.set_classes(PROMPTS)
        out = ROOT / "bench" / "out" / name.replace(".pt", "")
        out.mkdir(parents=True, exist_ok=True)
        for im in imgs:
            t = time.perf_counter()
            r = model.predict(str(im), conf=0.15, imgsz=640, device=0, verbose=False)[0]
            ms = 1000 * (time.perf_counter() - t)
            counts = {}
            for c in r.boxes.cls.tolist():
                counts[r.names[int(c)]] = counts.get(r.names[int(c)], 0) + 1
            r.save(str(out / im.name), masks=False)
            rows.append({"model": name, "image": im.name, "counts": counts, "ms": round(ms, 1)})
            print(f"{name:20s} {im.name:14s} {ms:6.0f}ms {counts}")
        print(name, "peak VRAM MB:", round(torch.cuda.max_memory_allocated() / 1e6))
        torch.cuda.reset_peak_memory_stats()
    (ROOT / "bench" / "materials_results.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
