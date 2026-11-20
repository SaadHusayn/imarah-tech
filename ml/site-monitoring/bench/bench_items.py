"""Per-item material detection: which approach boxes each cement bag / brick stack separately?
Run on the VPS:  cd ~/FYP/models && ../venv/bin/python ../bench/bench_items.py
Writes one contact sheet per approach to ~/FYP/bench/out/items_<approach>.jpg
"""
import sys, time, urllib.request
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import bench_materials as bm

ROOT = Path.home() / "FYP"
OUT = ROOT / "bench" / "out"
MATERIALS = ["cement bag", "brick", "concrete block", "steel rebar", "pile of sand"]
KEEP_OLD = ["cement_2", "cement_0", "red_0", "steel_2", "concrete_0"]


def sheet(name, tiles):
    tiles = [cv2.resize(t, (400, 300)) for t in tiles]
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 4)
    cv2.imwrite(str(OUT / f"items_{name}.jpg"), np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]), [cv2.IMWRITE_JPEG_QUALITY, 75])


def draw(img, dets):  # dets: [(box, label, conf)]
    img = img.copy()
    s = max(img.shape[:2]) / 640
    for n, (b, label, conf) in enumerate(dets, 1):
        x1, y1, x2, y2 = map(int, b)
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), max(2, int(2 * s)))
        cv2.putText(img, f"#{n} {label} {conf:.2f}", (x1, max(int(18 * s), y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * s, (0, 255, 0), max(2, int(2 * s)))
    return img


def run(name, imgs, fn):
    tiles, t0 = [], time.perf_counter()
    for im in imgs:
        dets = fn(im)
        tiles.append(draw(cv2.imread(str(im)), dets))
        counts = {}
        for _, label, _ in dets:
            counts[label] = counts.get(label, 0) + 1
        print(f"{name:14s} {im.name:14s} {counts}")
    print(f"{name}: {1000 * (time.perf_counter() - t0) / len(imgs):.0f} ms/img, peak VRAM {torch.cuda.max_memory_allocated() / 1e6:.0f} MB")
    torch.cuda.reset_peak_memory_stats()
    sheet(name, tiles)


def main():
    bm.QUERIES = ["bag of cement", "cement bags construction site", "pile of bricks construction", "sacks of cement"]
    bm.fetch_samples(2)
    imgs = [p for p in sorted(bm.SAMPLES.glob("*.jpg")) if p.stem in KEEP_OLD or p.stem.split("_")[0] in ("bag", "pile", "sacks")]
    print(len(imgs), "images:", [p.stem for p in imgs])
    which = sys.argv[1:] or ["cementbag", "yoloe", "owlv2", "segclip"]

    if "cementbag" in which:
        from ultralytics import YOLO
        pt = ROOT / "models" / "materials" / "vsmidhun21_cementbag.pt"
        if not pt.exists():
            pt.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve("https://github.com/vsmidhun21/CementBag/raw/HEAD/best.pt", pt)
        from bench_ppe import unsafe
        assert not unsafe(pt), unsafe(pt)
        m = YOLO(pt)
        print("cementbag classes:", m.names)
        run("cementbag", imgs, lambda im: [(b, r.names[int(c)], s) for r in m.predict(str(im), conf=0.25, device=0, verbose=False)
                                           for b, s, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist())])

    if "yoloe" in which:
        from ultralytics import YOLOE
        m = YOLOE("yoloe-26l-seg.pt")
        m.set_classes(MATERIALS)
        run("yoloe26l", imgs, lambda im: [(b, r.names[int(c)], s) for r in m.predict(str(im), conf=0.1, device=0, verbose=False)
                                          for b, s, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist())])

    if "owlv2" in which:
        from transformers import Owlv2ForObjectDetection, Owlv2Processor
        proc = Owlv2Processor.from_pretrained("google/owlv2-base-patch16-ensemble")
        m = Owlv2ForObjectDetection.from_pretrained("google/owlv2-base-patch16-ensemble").cuda().eval()

        def owl(im):
            pil = Image.open(im).convert("RGB")
            inputs = proc(text=[[f"a photo of a {x}" for x in MATERIALS]], images=pil, return_tensors="pt").to("cuda")
            with torch.no_grad():
                out = m(**inputs)
            side = max(pil.size)  # OWLv2 pads the image to a square
            res = proc.post_process_grounded_object_detection(out, threshold=0.2, target_sizes=[(side, side)])[0]
            return [(b, MATERIALS[int(l)], s) for b, s, l in zip(res["boxes"].tolist(), res["scores"].tolist(), res["labels"].tolist())]
        run("owlv2", imgs, owl)
        del m
        torch.cuda.empty_cache()

    if "segclip" in which:
        from transformers import AutoModel, AutoProcessor
        from ultralytics import FastSAM
        sam = FastSAM("FastSAM-s.pt")
        proc, clip = AutoProcessor.from_pretrained("openai/clip-vit-base-patch16"), AutoModel.from_pretrained("openai/clip-vit-base-patch16").cuda().eval()
        prompts = {"cement bag": ["a cement bag", "a sack of cement"], "brick": ["a stack of bricks", "a brick"], "concrete block": ["a concrete block"],
                   "steel rebar": ["a bundle of steel rebar rods"], "pile of sand": ["a pile of sand"],
                   "other": ["the ground", "a floor", "a wall", "a person", "a vehicle", "a wooden pallet", "the sky", "a building", "text or a logo", "a tree", "a machine"]}
        owner = [k for k, v in prompts.items() for _ in v]
        feats = lambda o: (lambda x: x / x.norm(dim=-1, keepdim=True))(getattr(o, "pooler_output", o))
        with torch.no_grad():
            t_emb = feats(clip.get_text_features(**proc(text=[p for v in prompts.values() for p in v], return_tensors="pt", padding=True).to("cuda")))

        def segclip(im):
            pil = Image.open(im).convert("RGB")
            area = pil.width * pil.height
            boxes = sam(str(im), retina_masks=False, imgsz=640, conf=0.4, iou=0.9, device=0, verbose=False)[0].boxes.xyxy.tolist()
            boxes = [b for b in boxes if 0.004 * area < (b[2] - b[0]) * (b[3] - b[1]) < 0.5 * area][:60]
            if not boxes:
                return []
            with torch.no_grad():
                probs = (100 * feats(clip.get_image_features(**proc(images=[pil.crop(tuple(map(int, b))) for b in boxes], return_tensors="pt").to("cuda"))) @ t_emb.T).softmax(-1).tolist()
            cand = []
            for b, row in zip(boxes, probs):
                score = {}
                for k, p in zip(owner, row):
                    score[k] = score.get(k, 0) + p
                best = max(score, key=score.get)
                if best != "other" and score[best] >= 0.6:
                    cand.append((b, best, score[best]))
            keep = []  # biggest first; drop a box that mostly sits inside one already kept (a part of the same item)
            for b, label, s in sorted(cand, key=lambda c: -(c[0][2] - c[0][0]) * (c[0][3] - c[0][1])):
                inside = lambda k: max(0, min(b[2], k[2]) - max(b[0], k[0])) * max(0, min(b[3], k[3]) - max(b[1], k[1])) / ((b[2] - b[0]) * (b[3] - b[1]))
                if all(inside(k[0]) < 0.6 for k in keep):
                    keep.append((b, label, s))
            return keep
        run("segclip", imgs, segclip)


if __name__ == "__main__":
    main()
