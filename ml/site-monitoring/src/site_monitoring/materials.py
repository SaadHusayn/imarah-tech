"""Materials: separate items with lasting ids, plus drawn zones classified as a whole.

Per item, two detectors whose results are merged (real-world comparison in docs/evaluation.pdf):
 - our own YOLO11s, trained on 8 Roboflow datasets (bench/train_materials.py): every brick in a stack, sand and
   gravel piles, and cement bags as a site camera sees them. Weak on close-up bags; its rebar class is not used.
 - OWLv2, a find-by-name detector: close-up cement bags, rebar, and any other name typed in.
   Skipped in fast mode (accurate=False): ~8x faster on CPU, misses close-up bags and rebar.
Per zone: CLIP ViT-B/16 says what is inside each drawn zone (a material, nothing, or something in the way).
"""

from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torchvision.ops import nms
from transformers import AutoModel, AutoProcessor
from ultralytics import YOLO

from site_monitoring import MODELS_DIR
from site_monitoring.logic import DEBOUNCE, new_zone, update_items, update_zone
from site_monitoring.runtime import DEVICE, LOCK

CLIP_NAME = "openai/clip-vit-base-patch16"
OWL_NAME = "google/owlv2-base-patch16-ensemble"

PROMPTS = {  # wording tested in bench/bench_zone_clip.py; any other material name falls back to "a photo of <name>"
    "cement bags": ["a stack of cement bags", "sacks of cement"],
    "bricks": ["a stack of bricks", "a pallet of red bricks"],
    "concrete blocks": ["a stack of concrete blocks"],
    "steel rebar": ["a bundle of steel rebar rods", "steel reinforcement bars"],
    "sand": ["a pile of sand", "a heap of gravel"],
    "empty": ["empty bare ground", "an empty concrete floor", "an empty asphalt surface", "grass", "an empty table", "a blank wall"],
    "other": ["a person", "a construction worker", "a truck"],
}
DEFAULT_MATERIALS = [m for m in PROMPTS if m not in ("empty", "other")]
MAT_CLASSES = {"cement bag": ("cement bags", 0.4), "brick": ("bricks", 0.5), "sand": ("sand", 0.6), "gravel": ("gravel", 0.6)}  # its class -> (name, minimum confidence)
MAX_EMBEDDED = 40  # above this many items in a frame (a brick stack), skip the look-alike matching: too slow, and bricks all look the same
ITEM_PROMPTS = {"cement bags": "a photo of a cement bag", "bricks": "a photo of a brick", "concrete blocks": "a photo of a concrete block",
                "steel rebar": "a photo of a steel rebar", "sand": "a photo of a pile of sand"}


def _features(out):
    out = getattr(out, "pooler_output", out)  # newer transformers return an output object, older ones a tensor
    return out / out.norm(dim=-1, keepdim=True)


class MaterialsModel:
    def __init__(self, weights: Path | str = MODELS_DIR / "materials_yolo11s.pt"):
        self.yolo = YOLO(str(weights))
        self._clip = None
        self._owl = None
        self._text: dict[tuple[str, ...], tuple[torch.Tensor, list[str]]] = {}

    # ---- models, loaded on first use (CLIP ~600 MB, OWLv2 ~620 MB download) ----------------
    def clip(self):
        if self._clip is None:
            self._clip = AutoProcessor.from_pretrained(CLIP_NAME), AutoModel.from_pretrained(CLIP_NAME).to(DEVICE).eval()
        return self._clip

    def owl(self):
        if self._owl is None:
            from transformers import Owlv2ForObjectDetection, Owlv2Processor
            self._owl = Owlv2Processor.from_pretrained(OWL_NAME), Owlv2ForObjectDetection.from_pretrained(OWL_NAME).to(DEVICE).eval()
        return self._owl

    @property
    def owl_loaded(self) -> bool:
        return self._owl is not None

    # ---- detectors -------------------------------------------------------------------------
    def detect_trained(self, img, names):
        with LOCK:
            r = self.yolo.predict(img, conf=0.4, imgsz=800, device=DEVICE, verbose=False, max_det=1000)[0]
        dets = []
        for box, conf, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist()):
            name, min_conf = MAT_CLASSES.get(r.names[int(c)], (None, 1))
            if name in names and conf >= min_conf:
                dets.append({"label": name, "box": [round(v) for v in box], "conf": round(conf, 2)})
        return dets

    def detect_owl(self, img, names):
        proc, owl = self.owl()
        inputs = proc(text=[[ITEM_PROMPTS.get(n, f"a photo of {n}") for n in names]], images=img, return_tensors="pt").to(DEVICE)
        with LOCK, torch.no_grad():
            out = owl(**inputs)
        side = max(img.size)  # OWLv2 pads the image to a square, so boxes come back in that square's pixels
        res = proc.post_process_grounded_object_detection(out, threshold=0.3, target_sizes=[(side, side)])[0]
        dets = []
        for i in nms(res["boxes"], res["scores"], 0.5).tolist():  # one box per item even if two names matched it
            x1, y1, x2, y2 = res["boxes"][i].tolist()
            box = [round(max(0, x1)), round(max(0, y1)), round(min(img.width, x2)), round(min(img.height, y2))]
            if box[2] > box[0] and box[3] > box[1]:
                dets.append({"label": names[int(res["labels"][i])], "box": box, "conf": round(float(res["scores"][i]), 2)})
        return dets

    def detect_items(self, img, names, accurate=True):
        """Returns [{"label", "box" (pixels), "conf"}], one per separate item found."""
        dets = self.detect_trained(img, names + ["gravel"] if names == DEFAULT_MATERIALS else names)
        if accurate:
            dets += self.detect_owl(img, names)
        if not dets:
            return []
        keep = nms(torch.tensor([d["box"] for d in dets], dtype=torch.float32), torch.tensor([d["conf"] for d in dets]), 0.5)  # both found it: keep one
        return [dets[i] for i in keep.tolist()]

    # ---- CLIP --------------------------------------------------------------------------------
    def text_embeddings(self, names):
        if names not in self._text:
            owner = [n for n in names for _ in PROMPTS.get(n, [0])]
            prompts = [p for n in names for p in PROMPTS.get(n, [f"a photo of {n}"])]
            clip_proc, clip = self.clip()
            with LOCK, torch.no_grad():
                emb = _features(clip.get_text_features(**clip_proc(text=prompts, return_tensors="pt", padding=True).to(DEVICE)))
            self._text[names] = emb, owner
        return self._text[names]

    def embed(self, crops):
        """One unit vector per crop describing what it looks like (CLIP image features)."""
        clip_proc, clip = self.clip()
        with LOCK, torch.no_grad():
            return _features(clip.get_image_features(**clip_proc(images=crops, return_tensors="pt").to(DEVICE)))

    def classify(self, crops, names):
        """Returns (label, confidence) per crop; label is one of names."""
        t_emb, owner = self.text_embeddings(tuple(names))
        probs = (100 * self.embed(crops) @ t_emb.T).softmax(-1).tolist()
        out = []
        for row in probs:
            score = {}
            for name, p in zip(owner, row):
                score[name] = score.get(name, 0) + p
            best = max(score, key=score.get)
            out.append((best, round(score[best], 2)))
        return out

    # ---- one frame ---------------------------------------------------------------------------
    def analyze(self, img: Image.Image, state: dict, zones=(), names=None, confirm=DEBOUNCE, accurate=True) -> dict:
        """Finds each separate material item and gives it a lasting id, and checks each drawn zone.
        state: {"zones": {}, "items": []}, changed in place (see state.py to keep it on disk).
        zones: [(zone_id, [x1, y1, x2, y2] as 0-1 fractions of the frame)].
        An item keeps its id when it is moved. With zones drawn, only items inside a zone count as present:
        one taken out of the zones (outside_zone true) or no longer visible is "used".
        confirm: frames in a row needed before anything changes state (3 for live video; 1 for single photos).
        Item boxes are pixels of the image.
        """
        names = list(names or DEFAULT_MATERIALS)
        confirm = max(1, confirm)
        zone_list = list(zones)
        dets = self.detect_items(img, names, accurate)
        if 0 < len(dets) <= MAX_EMBEDDED:
            for d, emb in zip(dets, self.embed([img.crop(d["box"]) for d in dets]).cpu().numpy()):
                d["emb"] = np.asarray(emb, dtype=np.float32)  # what the item looks like, so it keeps its id when it is moved
        zone_px = [[b[0] * img.width, b[1] * img.height, b[2] * img.width, b[3] * img.height] for _, b in zone_list]
        # an item taken out of the marked zones counts as used, the same as one that is gone
        items = [{"id": it["id"], "label": it["label"], "box": it["box"], "outside_zone": it["outside"],
                  "status": "used" if it["status"] == "used" or it["outside"] else "present"}
                 for it in update_items(state["items"], dets, confirm, zone_px) if it["id"]]
        out = []
        if zone_list:
            crops = [img.crop((int(b[0] * img.width), int(b[1] * img.height), max(int(b[2] * img.width), int(b[0] * img.width) + 1),
                               max(int(b[3] * img.height), int(b[1] * img.height) + 1))) for _, b in zone_list]
            for (zid, _), zp, (label, conf) in zip(zone_list, zone_px, self.classify(crops, names + ["empty", "other"])):
                if label == "empty":  # a zone that still holds a present item is not empty, however much ground shows around it
                    label = next((it["label"] for it in items if it["status"] == "present"
                                  and zp[0] <= (it["box"][0] + it["box"][2]) / 2 <= zp[2] and zp[1] <= (it["box"][1] + it["box"][3]) / 2 <= zp[3]), label)
                z = update_zone(state["zones"].setdefault(zid, new_zone()), label, confirm)
                out.append({"id": zid, "sees": label, "confidence": conf, "status": z["status"], "material": z["material"]})
        by_material: dict[str, dict[str, int]] = {}
        for it in items:
            by_material.setdefault(it["label"], {"present": 0, "used": 0})[it["status"]] += 1
        return {"items": items, "zones": out,
                # everything the detectors found this frame, tracked or not (for drawing while an item is being confirmed)
                "detections": [{"label": d["label"], "box": d["box"], "conf": d["conf"]} for d in dets],
                "counts": {"items_present": sum(it["status"] == "present" for it in items),
                           "items_used": sum(it["status"] == "used" for it in items),
                           "by_material": by_material,
                           **{"zones_" + s: sum(z["status"] == s for z in out) for s in ("present", "used", "empty")}}}
