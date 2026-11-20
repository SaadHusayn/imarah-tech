"""Zone approach for materials: classify what is inside a region (material type or empty)
with a small zero-shot image/text model. Each sample photo's centre crop stands in for a drawn zone.
Run on the VPS:  cd ~/FYP && venv/bin/python bench/bench_zone_clip.py
"""
import sys, time
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoModel, AutoProcessor

sys.path.insert(0, str(Path(__file__).parent))
import bench_materials as bm

ROOT = Path.home() / "FYP"
LABELS = {  # label -> text prompts (probabilities of a label's prompts are summed)
    "cement bags": ["a stack of cement bags", "sacks of cement"],
    "bricks": ["a stack of bricks", "a pallet of red bricks"],
    "concrete blocks": ["a stack of concrete blocks"],
    "steel rebar": ["a bundle of steel rebar rods", "steel reinforcement bars"],
    "sand": ["a pile of sand", "a heap of gravel"],
    "empty": ["empty bare ground", "an empty concrete floor", "an empty asphalt surface", "grass"],
}
TRUTH = {"cement": "cement bags", "bricks": "bricks", "red": "bricks", "concrete": "concrete blocks", "rebar": "steel rebar",
         "steel": "steel rebar", "sand": "sand", "bare": "empty", "empty": "empty", "asphalt": "empty"}
MODELS = ["openai/clip-vit-base-patch32", "openai/clip-vit-base-patch16", "google/siglip2-base-patch16-224"]


def main():
    bm.QUERIES = ["bare soil ground", "empty concrete floor", "asphalt road surface texture"]
    bm.fetch_samples(3)
    imgs = sorted(bm.SAMPLES.glob("*.jpg"))
    crops = []
    for im in imgs:
        pil = Image.open(im).convert("RGB")
        w, h = pil.size
        crops.append(pil.crop((int(w * 0.2), int(h * 0.2), int(w * 0.8), int(h * 0.8))))
    prompts = [p for ps in LABELS.values() for p in ps]
    owner = [l for l, ps in LABELS.items() for _ in ps]
    for name in MODELS:
        proc, model = AutoProcessor.from_pretrained(name), AutoModel.from_pretrained(name).eval()
        kw = {"padding": "max_length", "max_length": 64} if "siglip" in name else {"padding": True}
        text = proc(text=prompts, return_tensors="pt", **kw)
        for dev in ("cuda", "cpu"):
            model.to(dev)
            torch.set_num_threads(8)
            ok, times = 0, []
            with torch.no_grad():
                t_emb = model.get_text_features(**text.to(dev))
                t_emb = getattr(t_emb, "pooler_output", t_emb)
                t_emb = t_emb / t_emb.norm(dim=-1, keepdim=True)
                for im, crop in zip(imgs, crops):
                    t = time.perf_counter()
                    i_emb = model.get_image_features(**proc(images=crop, return_tensors="pt").to(dev))
                    i_emb = getattr(i_emb, "pooler_output", i_emb)
                    probs = (100 * (i_emb / i_emb.norm(dim=-1, keepdim=True)) @ t_emb.T).softmax(-1)[0].tolist()
                    times.append(time.perf_counter() - t)
                    score = {}
                    for l, p in zip(owner, probs):
                        score[l] = score.get(l, 0) + p
                    pred = max(score, key=score.get)
                    truth = TRUTH[im.stem.split("_")[0]]
                    ok += pred == truth
                    if dev == "cuda":
                        print(f"  {im.name:16s} truth={truth:16s} pred={pred:16s} {score[pred]:.2f} {'' if pred == truth else 'X'}")
            print(f"{name:40s} {dev:5s} acc={ok}/{len(imgs)}  {1000 * sorted(times)[len(times) // 2]:.0f} ms/zone  params={sum(p.numel() for p in model.parameters()) / 1e6:.0f}M")
        del model


if __name__ == "__main__":
    main()
