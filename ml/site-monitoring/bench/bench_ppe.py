"""Head-to-head test of public PPE models on Ultralytics Construction-PPE val (200 imgs).
Run on the VPS:  cd ~/FYP && venv/bin/python bench/bench_ppe.py
Each model's own class names are mapped onto 5 shared ones, then scored at IoU 0.5 / conf 0.25.
"""
import glob, json, pickletools, re, sys, time, zipfile
from pathlib import Path

import numpy as np
import torch
from huggingface_hub import hf_hub_download
from ultralytics import YOLO
from ultralytics.utils.downloads import download

ROOT = Path.home() / "FYP"
CANDIDATES = [  # (repo, weight file)
    ("ayushgupta7777/safetyvision-yolov8", "v2/best.pt"),
    ("ayushgupta7777/safetyvision-yolov8", "best.pt"),
    ("killuminati1/construction-ppe-yolov8", "best.pt"),
    ("Hexmon/vyra-yolo-ppe-detection", "best.pt"),
    ("Hansung-Cho/yolov8-ppe-detection", "best.pt"),
    ("leeyunjai/yolo11-ppe", "ppe-11s.pt"),
    ("haroonx02/construction-ppe-yolo11n", "yolo11n_ppe.pt"),
    ("melihuzunoglu/ppe-detection", "best.pt"),
    ("mancalazure/construction-ppe-safety", "best.pt"),
    ("baskarmother/yolov8-ppe-construction", "best.pt"),
    ("constructelligence/construction-site-safety-hazards", "buildvision-hazards-v0.3.pt"),
    ("badmuriss/ppe-detection-yolov8s", "best.pt"),
]
GT = {0: "helmet", 2: "vest", 5: "person", 6: "no_helmet", 11: "no_vest"}  # construction-ppe.yaml ids
SHARED = ["helmet", "vest", "person", "no_helmet", "no_vest"]

# .pt files are pickles = code that runs on load. Refuse anything importing outside this list.
SAFE = re.compile(r"^(torch|ultralytics|collections|numpy|_codecs|copyreg|pathlib|datetime|argparse|types|__builtin__|builtins)(\.|$)")
BAD_BUILTINS = {"eval", "exec", "compile", "open", "__import__", "input", "breakpoint"}


def pickle_imports(pt):
    with zipfile.ZipFile(pt) as z:
        data = z.read(next(n for n in z.namelist() if n.endswith("data.pkl")))
    out, strs = set(), []
    for op, arg, _ in pickletools.genops(data):
        if op.name == "GLOBAL":
            out.add(arg.replace(" ", "."))
        elif op.name in ("SHORT_BINUNICODE", "BINUNICODE", "UNICODE"):
            strs.append(arg)
        elif op.name == "STACK_GLOBAL":
            out.add(f"{strs[-2]}.{strs[-1]}")
    return out


def unsafe(pt):
    return sorted(g for g in pickle_imports(pt)
                  if not SAFE.match(g) or (g.split(".")[0] in ("builtins", "__builtin__") and g.split(".")[-1] in BAD_BUILTINS))


def shared_name(name):
    n = re.sub(r"[-_]+", " ", name.lower()).strip()
    neg = bool(re.match(r"^(no|non|without|missing|not)\s*(?=\S)", n)) and not n.startswith(("none", "nose", "non ppe"))
    if re.search(r"helmet|hard ?hat", n):
        return "no_helmet" if neg else "helmet"
    if "vest" in n:
        return "no_vest" if neg else "vest"
    if n in ("person", "worker", "human", "people"):
        return "person"
    return None


def iou(a, b):  # a: (4,), b: (n,4) xyxy
    x1, y1 = np.maximum(a[0], b[:, 0]), np.maximum(a[1], b[:, 1])
    x2, y2 = np.minimum(a[2], b[:, 2]), np.minimum(a[3], b[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1]) - inter + 1e-9)


def match(pred, gt):
    """Greedy match, highest confidence first. pred: list of (conf, box). Returns tp, fp, fn."""
    gt = np.array(gt, dtype=float).reshape(-1, 4)
    used, tp = np.zeros(len(gt), bool), 0
    for _, box in sorted(pred, key=lambda p: -p[0]):
        if len(gt):
            ious = iou(np.array(box), gt)
            ious[used] = 0
            j = int(ious.argmax())
            if ious[j] >= 0.5:
                used[j], tp = True, tp + 1
    return tp, len(pred) - tp, int((~used).sum())


assert match([(0.9, [0, 0, 10, 10]), (0.8, [50, 50, 60, 60])], [[1, 1, 10, 10], [100, 100, 110, 110]]) == (1, 1, 1)
assert shared_name("NO-Hardhat") == "no_helmet" and shared_name("Safety Vest") == "vest" and shared_name("none") is None


def main():
    data = ROOT / "data" / "construction-ppe"
    if not data.exists():
        download("https://github.com/ultralytics/assets/releases/download/v0.0.0/construction-ppe.zip", dir=ROOT / "data")
    imgs = sorted(glob.glob(str(data / "images" / "val" / "*")))
    print(len(imgs), "val images")
    rows = []
    for repo, fname in CANDIDATES:
        tag = f"{repo}:{fname}"
        try:
            pt = hf_hub_download(repo, fname, local_dir=ROOT / "models" / "ppe" / repo.replace("/", "__"))
            bad = unsafe(pt)
            if bad:
                print("SKIP (unexpected imports in pickle)", tag, bad)
                continue
            model = YOLO(pt)
            names = model.names
            mapping = {i: shared_name(n) for i, n in names.items()}
            print("\n==", tag, "| classes:", list(names.values()))
            print("   mapped:", {names[i]: s for i, s in mapping.items() if s})
            stats = {c: [0, 0, 0] for c in SHARED}
            times = []
            for k, im in enumerate(imgs):
                t = time.perf_counter()
                r = model.predict(im, conf=0.25, imgsz=640, device=0, verbose=False)[0]
                if k >= 5:
                    times.append(time.perf_counter() - t)
                h, w = r.orig_shape
                pred = {c: [] for c in SHARED}
                for box, conf, cls in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist()):
                    if mapping.get(int(cls)):
                        pred[mapping[int(cls)]].append((conf, box))
                gt = {c: [] for c in SHARED}
                lab = Path(im.replace("/images/", "/labels/")).with_suffix(".txt")
                for line in lab.read_text().splitlines() if lab.exists() else []:
                    c, x, y, bw, bh = map(float, line.split()[:5])
                    if int(c) in GT:
                        gt[GT[int(c)]].append([(x - bw / 2) * w, (y - bh / 2) * h, (x + bw / 2) * w, (y + bh / 2) * h])
                for c in SHARED:
                    for i, v in enumerate(match(pred[c], gt[c])):
                        stats[c][i] += v
            supported = set(mapping.values())
            row = {"model": tag, "params_M": round(sum(p.numel() for p in model.model.parameters()) / 1e6, 1),
                   "gpu_ms": round(1000 * float(np.median(times)), 1), "vram_MB": round(torch.cuda.max_memory_allocated() / 1e6)}
            torch.cuda.reset_peak_memory_stats()
            for c in SHARED:
                tp, fp, fn = stats[c]
                row[c] = round(2 * tp / (2 * tp + fp + fn + 1e-9), 2) if c in supported else None  # F1
            row["mean_F1_helmet_vest_person"] = round(float(np.mean([row[c] or 0 for c in ("helmet", "vest", "person")])), 3)
            rows.append(row)
            print("  ", row)
            del model
            torch.cuda.empty_cache()
        except Exception as e:
            print("FAIL", tag, repr(e)[:300])
    rows.sort(key=lambda r: -r["mean_F1_helmet_vest_person"])
    (ROOT / "bench" / "ppe_results.json").write_text(json.dumps(rows, indent=1))
    print("\nRANKED (F1 per class):")
    for r in rows:
        print(f"{r['model']:70s} {r['params_M']:5}M {r['gpu_ms']:6}ms {r['vram_MB']:5}MB  " + "  ".join(f"{c}={r[c]}" for c in SHARED))


if __name__ == "__main__":
    sys.exit(main())
