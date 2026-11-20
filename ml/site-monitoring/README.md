# Site monitoring models — safety gear and materials

> **Now part of the Imarah.Tech repo** (copied from `HadiAbbasIsDev/FYP-I` @ `8d6a5db`). The model code moved
> into the importable package `src/site_monitoring/` (`ppe.py`, `materials.py`, `logic.py`, `state.py`) so this
> test app and the Imarah CV station call the same functions. Behaviour unchanged, plus an `accurate` switch for
> materials (false = skip OWLv2) and the person's detection confidence in `ppe_report`. In the product it runs
> behind `/station/safety` and `/station/materials` — see `docs/cv-site-monitoring.md`.

Hadi's part of the Smart Construction Site Monitoring System: two models behind one small API, plus a test page.

- **Safety gear** — finds each person and says whether they wear a helmet and a vest.

**How well it works, with real-world test photos: [docs/evaluation.pdf](docs/evaluation.pdf).**

- **Materials** — two checks on the same picture, for cement bags, bricks, concrete blocks, steel rebar, sand, or any name you type:
  - **Per item:** every separate item is boxed and gets its own number (cement bags #1, #2 …), which it keeps when it is moved. Draw a zone around the storage area: an item taken out of the zone, or no longer visible, is marked `used`. Things that were never inside a zone are not counted.
  - **Per zone:** for piles and stacks, you draw a zone and the model says what is in it and tracks it: `empty` (nothing delivered yet) → `present` (unused) → `used` (it was there, now it is gone).

Crack detection is not in here; it is already built and deployed separately.

## Run it

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt   # once
.venv/bin/uvicorn app:app --port 8300
```

(Or reuse the station's venv: `../../services/cv-station/.venv/bin/uvicorn app:app --port 8300`.)

Open http://localhost:8300. Pick **Safety gear** or **Materials**, then upload a photo or video or start the camera. In Materials, drag on the picture to draw zones. `samples/` has photos to try. The first Materials request downloads the two material models (about 1.2 GB together) from Hugging Face.

That install pulls the GPU build of PyTorch (several GB). No GPU, or a slow connection? Install the CPU build first, then the rest:

```bash
uv pip install --python .venv/bin/python torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

Measured speed per frame, through the app's own endpoints:

| Where | Safety gear | Materials |
|---|---|---|
| This laptop, GPU (NVIDIA T500, 4 GB) | 0.06 s | 2.9 s |
| This laptop, CPU only (8 threads) | 0.19 s | 8.3 s |

Almost all of the materials time is OWLv2, one of the two item detectors. On the VPS GPU a materials frame takes about 0.4 s.

Tests for the decision rules: `python3 test_logic.py` (no dependencies; also run by CI and `make test`)

## API (for the backend)

Interactive docs are at `/docs`. Both endpoints take a multipart form with an `image` file (JPEG or PNG).

**`POST /api/ppe`** — boxes are pixels of the uploaded image.

```json
{"people": [{"box": [412, 80, 590, 620], "helmet": true, "vest": false, "too_far": false, "missing": ["vest"]}],
 "gear": [{"label": "helmet", "box": [455, 82, 540, 150], "conf": 0.91}],
 "counts": {"people": 1, "compliant": 0, "violations": 1, "too_far": 0}}
```

`too_far` means the person is too small in the frame to judge, so no violation is raised.

**`POST /api/materials`** — extra form fields:

| Field | Meaning |
|---|---|
| `zones` | Optional JSON list of `{"id": "Z1", "box": [x1, y1, x2, y2]}`, box as 0–1 fractions of the frame |
| `session` | Any string. Send the same one for every frame of one camera so present → used is remembered |
| `materials` | Optional comma-separated names to look for instead of the defaults |
| `confirm` | Frames in a row needed before an item or zone changes state. Default 3 (live video); send 1 for single photos |

```json
{"items": [{"id": 1, "label": "cement bags", "box": [120, 340, 310, 470], "status": "present", "outside_zone": false},
           {"id": 2, "label": "cement bags", "box": [700, 350, 890, 480], "status": "used", "outside_zone": true}],
 "zones": [{"id": "Z1", "sees": "empty", "confidence": 0.99, "status": "used", "material": "cement bags"}],
 "counts": {"items_present": 1, "items_used": 1, "by_material": {"cement bags": {"present": 1, "used": 1}},
            "zones_present": 0, "zones_used": 1, "zones_empty": 0}}
```

Item boxes are pixels of the uploaded image. An item keeps its `id` for as long as the session lasts:

- From frame to frame an item is matched by position first.
- A frame with more than 40 items (a brick stack can have hundreds) is matched by position only.
- If it is no longer where it was and a look-alike with the same label shows up elsewhere, that is treated as the same item moved, and it keeps its `id` (matched on CLIP image similarity, threshold 0.7).
- With zones drawn, `status` is `present` only while the item is inside a zone. Taken out of every zone it is `used` with `outside_zone: true`; no longer visible it is `used` with `outside_zone: false`. Put back, it is `present` again.
- Something that appears outside the zones and matches no known item is not stock and is not listed. With no zones, the whole picture is the storage area.

For zones, `sees` is what the zone contains in this frame and `status` is the tracked state. A person or vehicle blocking a zone does not change it.

Nothing changes state until `confirm` frames in a row agree. Item and zone history is kept in memory and is lost when the server restarts.

## Which models, and why

Everything was tested on the VPS (`~/FYP`, Tesla P100); the scripts are in `bench/`.

### Safety gear: YOLOv8s from [killuminati1/construction-ppe-yolov8](https://huggingface.co/killuminati1/construction-ppe-yolov8)

12 public models were scored on the 200 labelled validation photos of Ultralytics' Construction-PPE dataset (`bench/bench_ppe.py`, full numbers in `bench/ppe_results.json`). F1 at IoU 0.5, confidence 0.25:

| Model | Size | Helmet | Vest | Person |
|---|---|---|---|---|
| **killuminati1/construction-ppe-yolov8 (YOLOv8s)** | **11.1M params, 22 MB** | **0.78** | **0.81** | **0.87** |
| melihuzunoglu/ppe-detection (YOLO11n) | 2.6M | 0.79 | 0.80 | 0.84 |
| leeyunjai/yolo11-ppe (YOLO11s) | 9.4M | 0.74 | 0.84 | 0.84 |
| haroonx02/construction-ppe-yolo11n | 2.6M | 0.75 | 0.81 | 0.82 |
| Hansung-Cho/yolov8-ppe-detection (YOLOv8n) | 3.0M | 0.74 | 0.78 | 0.84 |
| constructelligence/construction-site-safety-hazards (YOLOv8s) | 11.1M | 0.71 | 0.72 | 0.90 |
| Hexmon/vyra-yolo-ppe-detection (YOLOv8m) | 25.9M | 0.66 | 0.79 | 0.01 |

The top two tie here. On 11 real-world worker photos (20 workers, `bench/eval_realworld.py`) the larger one found 19 workers against 14 and recognised hi-vis jackets on 5 of 8 against 0, so it is the one in use. `models/ppe_yolo11n.pt` is the smaller one, kept for machines where speed matters more.

Every model was poor on its own "no helmet" / "no vest" classes (F1 0.13–0.6). So a violation here means "a person with no helmet or vest box on them" (`src/site_monitoring/logic.py`), not a "no helmet" detection.

### Materials, per item: our own YOLO11s merged with [google/owlv2-base-patch16-ensemble](https://huggingface.co/google/owlv2-base-patch16-ensemble)

No public detector handled construction materials: Astra Vision could not be loaded, Roboflow's ready-made models and text-prompted YOLOE found almost nothing on test photos, and segment-then-classify boxed fragments (`bench/bench_items.py`, `bench/roboflow.py`). Two detectors are used together because each is strong where the other is weak:

- **`models/materials_yolo11s.pt`** — trained for this project on 8 Roboflow Universe datasets (5,378 photos, CC BY 4.0; `bench/roboflow.py` downloads them, `bench/train_materials.py` merges and trains). On 1,676 held-out photos: cement bag 0.98, brick 0.96, gravel 0.93, sand 0.87, rebar 0.32 mAP50. It boxes every brick in a stack and finds piles; it is weak on close-up cement bags, and its rebar class is not used.
- **OWLv2** — finds things by name with no training: close-up cement bags, rebar, and any other material name typed in.

Photos found on 45 real-world photos from outside the training data:

| Photos showing | Trained model alone | OWLv2 alone | Combined (in the app) |
|---|---|---|---|
| Cement bags (12) | 4 | 8 | 8 |
| Bricks (7) | 7 | 1 | 7 |
| Rebar (5) | 1 | 5 | 5 |
| Sand or gravel pile (6) | 6 | 2 | 4 |
| No material (15), false alarms | 10 | 3 | 3 |

### Materials, per zone: [openai/clip-vit-base-patch16](https://huggingface.co/openai/clip-vit-base-patch16)

Piles are not separate objects, so a drawn zone is classified as a whole instead. What was tried on 24–32 real photos:

| Approach | Result |
|---|---|
| Astra Vision (the only public model trained on cement bags, bricks, blocks, steel bar) | Cannot be loaded: custom architecture, source repo deleted |
| YOLOE-26s/m, YOLOE-11s with text prompts | Fast, but found cement bags in at most 1 of 4 cement photos |
| Grounding DINO tiny, LLMDet tiny, MM Grounding DINO tiny | 172M params, 2 GB VRAM, about 350 ms a frame, and labels still noisy |
| **CLIP ViT-B/16 on the zone crop** | **28 of 32 correct**, 20 ms a zone on GPU, about 0.3 s on CPU |
| CLIP ViT-B/32, SigLIP2 base | 23 of 32 and 26 of 32 |

It needs no training, and new material names work by typing them.

## Known limits

- Bricks are boxed one by one even in a stack. Cement bags are found when separate or seen from a site camera; close-up stacks of bags are often missed or boxed as bricks. Draw a zone around those.
- Hi-vis jackets and coveralls are often not recognised as a vest, which raises false "no vest" violations.
- Identity is by looks. Two items that look alike (two identical bags) cannot be told apart, so if one leaves and another arrives the newcomer takes the old number. The 0.7 threshold was set from 9 items, not site footage.
- The item detector sometimes adds a wrong extra box (for example a "concrete blocks" box on a cement bag photo).
- All real-world scores are on small sets of web photos (5 to 15 per group), not site footage.
- The safety-gear benchmark may flatter models that trained on the same public dataset.
- A person whose head is cut off by the frame edge reads as "no helmet".
- The model weights are AGPL-3.0 (Ultralytics). Fine for the FYP; check before any commercial use.
