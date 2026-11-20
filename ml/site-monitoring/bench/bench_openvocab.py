"""Compare text-prompted (zero-shot) detectors on the construction-material sample photos.
Run on the VPS:  cd ~/FYP && venv/bin/python bench/bench_openvocab.py
Annotated results land in ~/FYP/bench/out/<model>/.
"""
import time
from pathlib import Path

import cv2
import torch
from PIL import Image
from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

ROOT = Path.home() / "FYP"
PROMPTS = ["cement bag", "brick", "concrete block", "steel rebar", "pile of sand"]
MODELS = ["IDEA-Research/grounding-dino-tiny", "iSEE-Laboratory/llmdet_tiny",
          "openmmlab-community/mm_grounding_dino_tiny_o365v1_goldg_v3det"]


def main():
    imgs = sorted((ROOT / "data" / "material_samples").glob("*.jpg"))
    for name in MODELS:
        try:
            proc = AutoProcessor.from_pretrained(name)
            model = AutoModelForZeroShotObjectDetection.from_pretrained(name).cuda().eval()
        except Exception as e:
            print("FAIL", name, repr(e)[:200])
            continue
        out = ROOT / "bench" / "out" / name.split("/")[-1]
        out.mkdir(parents=True, exist_ok=True)
        for im in imgs:
            pil = Image.open(im).convert("RGB")
            t = time.perf_counter()
            inputs = proc(images=pil, text=[PROMPTS], return_tensors="pt").to("cuda")
            with torch.no_grad():
                res = proc.post_process_grounded_object_detection(model(**inputs), threshold=0.3, target_sizes=[pil.size[::-1]])[0]
            ms = 1000 * (time.perf_counter() - t)
            img, counts = cv2.imread(str(im)), {}
            for box, score, label in zip(res["boxes"].tolist(), res["scores"].tolist(), res.get("text_labels", res.get("labels"))):
                counts[label] = counts.get(label, 0) + 1
                x1, y1, x2, y2 = map(int, box)
                cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(img, f"{label} {score:.2f}", (x1, max(12, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            cv2.imwrite(str(out / im.name), img)
            print(f"{name.split('/')[-1][:28]:28s} {im.name:16s} {ms:5.0f}ms {counts}")
        print(name, "params M:", round(sum(p.numel() for p in model.parameters()) / 1e6), "peak VRAM MB:", round(torch.cuda.max_memory_allocated() / 1e6))
        del model
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()


if __name__ == "__main__":
    main()
