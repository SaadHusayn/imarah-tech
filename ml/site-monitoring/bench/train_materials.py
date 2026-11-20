"""Merge the Roboflow datasets into one 5-class material dataset and train a YOLO11 detector on it.
Run on the VPS from ~/FYP (after `bench/roboflow.py fetch`):
  venv/bin/python bench/train_materials.py merge      # -> data/materials/ (images are symlinks)
  venv/bin/python bench/train_materials.py train      # -> runs/materials/weights/best.pt
"""
import hashlib, sys
from pathlib import Path

ROOT = Path.home() / "FYP"
SRC, OUT = ROOT / "data" / "roboflow", ROOT / "data" / "materials"
CLASSES = ["cement bag", "brick", "rebar", "sand", "gravel"]
# dataset folder -> {its class name: ours}. Classes not listed are dropped.
# timber_brick_log_rebar's "rebar" is left out: it boxes single rod ends, while construction-item boxes whole rebar piles.
KEEP = {
    "cement_pabbles_sanddataset": {"cement_packet": "cement bag", "sand stock": "sand", "stone pebble": "gravel"},
    "timber_brick_log_rebar": {"brick": "brick"},
    "construction-item": {"rebar": "rebar"},
    "construction_material_dataset": {"Sand": "sand", "Crush": "gravel", "Aggregate": "gravel"},
    "bag-detection-son9k": {"Lanwa Cement": "cement bag", "Lanwa Super": "cement bag", "ONYX OPC": "cement bag", "ONYX PCC": "cement bag"},
    "cement-bag-detection-ncncb": {"Acc_bag": "cement bag", "cement bag": "cement bag", "jk super": "cement bag", "mycem_bag": "cement bag", "ultratech_bag": "cement bag"},
    "cement_bag_detection-0e6yn": {"25kg_bag": "cement bag", "50kg_bag": "cement bag"},
    "bag-counter": {"bag": "cement bag"},
}


def to_box(values):
    """A YOLO label row is either x y w h, or a polygon x1 y1 x2 y2 ...; return x y w h either way."""
    if len(values) == 4:
        return values
    xs, ys = values[0::2], values[1::2]
    return [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys)]


assert to_box([0.5, 0.5, 0.2, 0.2]) == [0.5, 0.5, 0.2, 0.2]
assert [round(v, 2) for v in to_box([0.1, 0.2, 0.5, 0.2, 0.5, 0.6, 0.1, 0.6])] == [0.3, 0.4, 0.4, 0.4]


def merge():
    import yaml
    counts = {s: dict.fromkeys(CLASSES, 0) for s in ("train", "val")}
    n_img = {"train": 0, "val": 0}
    for ds, mapping in KEEP.items():
        names = yaml.safe_load((SRC / ds / "data.yaml").read_text())["names"]
        one_split = len([s for s in ("train", "valid", "test") if (SRC / ds / s).exists()]) == 1
        for img in sorted((SRC / ds).glob("*/images/*")):
            label = img.parent.parent / "labels" / (img.stem + ".txt")
            rows = [l.split() for l in label.read_text().splitlines() if l.strip()] if label.exists() else []
            kept = [(CLASSES.index(mapping[names[int(r[0])]]), to_box([float(v) for v in r[1:]])) for r in rows if names[int(r[0])] in mapping]
            if rows and not kept:
                continue  # only held things we do not train on; an image with no labels at all stays as a negative example
            if one_split:  # no train/val split in the source: make a stable 85/15 one
                split = "val" if int(hashlib.md5(img.name.encode()).hexdigest(), 16) % 100 < 15 else "train"
            else:
                split = "train" if img.parent.parent.name == "train" else "val"
            for sub in ("images", "labels"):
                (OUT / sub / split).mkdir(parents=True, exist_ok=True)
            dst = OUT / "images" / split / f"{ds}__{img.name}"
            if not dst.exists():
                dst.symlink_to(img)
            (OUT / "labels" / split / f"{ds}__{img.stem}.txt").write_text("".join(f"{c} {' '.join(f'{v:.6f}' for v in b)}\n" for c, b in kept))
            n_img[split] += 1
            for c, _ in kept:
                counts[split][CLASSES[c]] += 1
    (OUT / "data.yaml").write_text(yaml.safe_dump({"path": str(OUT), "train": "images/train", "val": "images/val", "names": dict(enumerate(CLASSES))}))
    print("images:", n_img)
    for s in counts:
        print(s, "boxes:", counts[s])


def train():
    from ultralytics import YOLO
    last = ROOT / "runs" / "materials" / "weights" / "last.pt"
    if last.exists():  # an interrupted run: carry on from its last finished epoch
        YOLO(str(last)).train(resume=True)
        return
    # 11s at 800 px rather than 11n at 640: site-camera frames hold dozens of bags only 15-30 px wide
    YOLO("yolo11s.pt").train(data=str(OUT / "data.yaml"), imgsz=800, epochs=30, batch=8, workers=8, patience=8,
                             project=str(ROOT / "runs"), name="materials", exist_ok=True, device=0)


if __name__ == "__main__":
    {"merge": merge, "train": train}[sys.argv[1]]()
