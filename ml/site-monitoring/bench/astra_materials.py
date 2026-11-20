"""Try Astra Vision (YOLOX-S fine-tuned on construction materials) on the sample photos,
then export it to ONNX so the laptop needs no torch/yolox.
Run on the VPS:  cd ~/FYP && venv/bin/python bench/astra_materials.py
"""
import sys, time
from pathlib import Path

import cv2
import numpy as np
import torch
from huggingface_hub import hf_hub_download
from yolox.exp import Exp
from yolox.utils import postprocess

ROOT = Path.home() / "FYP"
CLASSES = ["steel bar", "cement_bags", "concrete_blocks", "red bricks", "no_helmet", "no_safety_vest", "helmet", "safety_vest"]


def load(fname):
    exp = Exp()
    exp.num_classes, exp.depth, exp.width = 8, 0.33, 0.50
    model = exp.get_model()
    # weights_only=True: tensors only, so the pickle cannot run code (HF flags these files "caution")
    numpy_data_types = [np._core.multiarray.scalar, np.dtype, *{type(np.dtype(t)) for t in ("f4", "f8", "i4", "i8")}]
    with torch.serialization.safe_globals(numpy_data_types):
        ckpt = torch.load(hf_hub_download("Astramaan/astra-vision", fname, local_dir=ROOT / "models" / "materials"), map_location="cpu", weights_only=True)
    model.load_state_dict(ckpt.get("model", ckpt))
    return model.eval()


def letterbox(img, size=640):
    r = min(size / img.shape[0], size / img.shape[1])
    out = np.full((size, size, 3), 114, np.uint8)
    rs = cv2.resize(img, (int(img.shape[1] * r), int(img.shape[0] * r)))
    out[: rs.shape[0], : rs.shape[1]] = rs
    return out.transpose(2, 0, 1)[None].astype(np.float32), r


def main():
    imgs = sorted((ROOT / "data" / "material_samples").glob("*.jpg"))
    for fname in ("astra_vision_v1_best.pth", "astra_vision_v2_best.pth"):
        model = load(fname).cuda()
        out = ROOT / "bench" / "out" / fname.replace("_best.pth", "")
        out.mkdir(parents=True, exist_ok=True)
        for im in imgs:
            img = cv2.imread(str(im))
            x, r = letterbox(img)
            t = time.perf_counter()
            with torch.no_grad():
                det = postprocess(model(torch.from_numpy(x).cuda()), 8, 0.3, 0.45, class_agnostic=True)[0]
            ms = 1000 * (time.perf_counter() - t)
            counts = {}
            for *box, obj, cls_conf, cls in (det.cpu().tolist() if det is not None else []):
                name = CLASSES[int(cls)]
                counts[name] = counts.get(name, 0) + 1
                x1, y1, x2, y2 = (int(v / r) for v in box)
                cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(img, f"{name} {obj * cls_conf:.2f}", (x1, max(12, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            cv2.imwrite(str(out / im.name), img)
            print(f"{fname[:15]} {im.name:16s} {ms:5.0f}ms {counts}")
    if len(sys.argv) > 1:  # e.g. `astra_materials.py astra_vision_v1_best.pth` -> export that one
        model = load(sys.argv[1])
        model.head.decode_in_inference = True  # output (1, 8400, 13): cx, cy, w, h, obj, 8 class scores, in 640-px input space
        dst = ROOT / "models" / "materials" / "astra_materials.onnx"
        torch.onnx.export(model, torch.zeros(1, 3, 640, 640), str(dst), input_names=["images"], output_names=["output"], opset_version=17)
        print("exported", dst, round(dst.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
