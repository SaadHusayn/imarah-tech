"""Build docs/evaluation.pdf from the measured results in bench/results/ and bench/ppe_results.json.
Run from the project folder:  .venv/bin/python bench/make_report.py
"""
import csv, io, json, statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = Path(__file__).parent
RES, OUT = HERE / "results", HERE.parent / "docs" / "evaluation.pdf"
W = A4[0] - 4 * cm  # text width

# chart colours: first three slots of the dataviz reference palette (validated colour-blind safe on a light surface)
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#fcfcfb"

# ---------------------------------------------------------------- data
ppe_bench = json.loads((HERE / "ppe_results.json").read_text())
val = json.loads((RES / "val_per_class.json").read_text())
rw = json.loads((RES / "realworld.json").read_text())
rw_conf = json.loads((RES / "realworld_conf.json").read_text())
ppe_models = json.loads((RES / "realworld_ppe_models.json").read_text())
curve = [{k.strip(): float(v) for k, v in row.items()} for row in csv.DictReader((RES / "results.csv").open())]

GROUPS = ["cement bag", "brick", "rebar", "sand or gravel pile"]
METHODS = [("trained", "Trained YOLO11s"), ("owlv2", "OWLv2"), ("combined", "Combined (in the app)")]


def found(group, method):
    rows = [r for r in rw if r["expected"] == group]
    return sum(any(k in r[method] for k in r["accept"]) for r in rows), len(rows)


def false_alarms(method):
    rows = [r for r in rw if r["expected"] == "nothing"]
    return sum(bool(r[method]) for r in rows), len(rows)


# Counted by hand from the 11 usable worker photos (the 12th is too dark to judge): who is visible and what they wear.
PPE_TRUTH = {"workers": 20, "helmets": 19, "hi-vis": 8}
PPE_DARK_PHOTO = "ppe__6.jpg"
HIVIS_PHOTOS = {"ppe__8.jpg", "ppe__9.jpg", "ppe__10.jpg", "ppe__11.jpg"}  # the only photos where anyone wears hi-vis


def ppe_real(model):
    rows = [r for r in ppe_models[model] if r["image"] != PPE_DARK_PHOTO]
    return {"workers": sum(r["people"] for r in rows), "helmets": sum(r["helmet"] for r in rows),
            "hi-vis": sum(r["vest"] for r in rows if r["image"] in HIVIS_PHOTOS),
            "false vest": sum(r["vest"] for r in rows if r["image"] not in HIVIS_PHOTOS)}


# ---------------------------------------------------------------- charts
def chart(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


def style(ax):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    ax.tick_params(colors=MUTED, length=0, labelsize=8)
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def training_chart():
    fig, ax = plt.subplots(figsize=(7.2, 2.7))
    style(ax)
    x = [r["epoch"] for r in curve]
    for key, color, name in (("metrics/mAP50(B)", BLUE, "mAP50"), ("metrics/mAP50-95(B)", ORANGE, "mAP50-95")):
        y = [r[key] for r in curve]
        ax.plot(x, y, color=color, linewidth=2, label=name)
        ax.annotate(f"{name} {y[-1]:.2f}", (x[-1], y[-1]), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8, color=INK2)
    ax.set_xlim(1, 30)
    ax.set_ylim(0.3, 0.9)
    ax.set_xlabel("training pass (epoch)", fontsize=8, color=INK2)
    ax.set_title("Accuracy on the 1,676 held-out photos after each training pass", fontsize=9.5, color=INK, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="lower right", labelcolor=INK2)
    fig.subplots_adjust(right=0.86)
    return chart(fig)


def realworld_chart():
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    style(ax)
    width = 0.24
    for i, ((key, name), color) in enumerate(zip(METHODS, (BLUE, ORANGE, AQUA))):
        for j, g in enumerate(GROUPS):
            n, total = found(g, key)
            xpos = j + (i - 1) * (width + 0.02)
            ax.bar(xpos, 100 * n / total, width, color=color, label=name if j == 0 else None)
            ax.text(xpos, 100 * n / total + 2, f"{n}/{total}", ha="center", va="bottom", fontsize=7.5, color=INK2)
    ax.set_xticks(range(len(GROUPS)))
    ax.set_xticklabels([f"{g}\n({found(g, 'trained')[1]} photos)" for g in GROUPS], fontsize=8, color=INK2)
    ax.set_ylim(0, 115)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_title("Real-world photos in which the material was found", fontsize=9.5, color=INK, loc="left")
    ax.legend(frameon=False, fontsize=8, ncols=3, loc="upper center", bbox_to_anchor=(0.5, -0.2), labelcolor=INK2)
    return chart(fig)


# ---------------------------------------------------------------- document pieces
ss = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=ss["Normal"], fontName="Helvetica", fontSize=9.5, leading=13.5, spaceAfter=6, textColor=colors.HexColor(INK))
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8, leading=10.5, textColor=colors.HexColor(INK2))
H1 = ParagraphStyle("h1", parent=BODY, fontName="Helvetica-Bold", fontSize=14, leading=18, spaceBefore=12, spaceAfter=6)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=8, spaceAfter=4)
TITLE = ParagraphStyle("title", parent=BODY, fontName="Helvetica-Bold", fontSize=20, leading=24, spaceAfter=4)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.5, leading=11, spaceAfter=0)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="Helvetica-Bold")
BULLET = ParagraphStyle("bullet", parent=BODY, leftIndent=12, firstLineIndent=-12, spaceAfter=3)


def P(text, s=BODY):
    return Paragraph(text, s)


def bullets(items):
    return [Paragraph("&bull;&nbsp;&nbsp;" + t, BULLET) for t in items]


def table(rows, widths, bold_rows=()):
    data = [[P(str(c), CELLB if i == 0 or i in bold_rows else CELL) for c in row] for i, row in enumerate(rows)]
    t = Table(data, colWidths=[w * W for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f0efec")),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor(GRID)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def picture(buf, width=W):
    img = PILImage.open(buf)
    buf.seek(0)
    return Image(buf, width=width, height=width * img.height / img.width)


def sheet(name, rows=None):
    """Result sheets are two stacked grids (trained model alone on top, the app's combined detector below), 300 px per row.
    rows: keep only that many rows from the bottom (the combined detector); None keeps the whole sheet."""
    img = PILImage.open(RES / name).convert("RGB")
    if rows:
        img = img.crop((0, img.height - rows * 300, img.width, img.height))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=72)
    buf.seek(0)
    return picture(buf)


def of(pair):
    return f"{pair[0]} of {pair[1]}"


# ---------------------------------------------------------------- content
def build():
    v_all, v_cls = val["all"], {c["class"]: c for c in val["classes"]}
    comb = {g: found(g, "combined") for g in GROUPS}
    fa = {k: false_alarms(k) for k, _ in METHODS}
    in_use, old, third = ppe_real("killuminati1 YOLOv8s"), ppe_real("melihuzunoglu YOLO11n (in use)"), ppe_real("leeyunjai YOLO11s")
    med = lambda key: round(statistics.median(r[key] for r in rw))
    sizes = sorted({sum(r["expected"] == g for r in rw) for g in GROUPS + ["nothing"]})
    story = []

    story += [P("Model evaluation", TITLE),
              P("Safety gear and material detection for the Smart Construction Site Monitoring System &middot; 16 November 2026", SMALL), Spacer(1, 8)]

    story += [P("Summary", H1)]
    story += bullets([
        f"<b>Safety gear.</b> Twelve public models were scored on 200 labelled site photos. Two tied at the top (helmet, vest and person F1 between 0.78 and 0.87). "
        f"On real-world worker photos the larger of the two found {in_use['workers']} of {PPE_TRUTH['workers']} workers against {old['workers']}, so it is the one in use.",
        f"<b>Materials, trained model.</b> A YOLO11s trained for this project on 5,378 photos scores mAP50 {v_all['mAP50']:.2f} on 1,676 held-out photos: "
        f"cement bags {v_cls['cement bag']['mAP50']:.2f}, bricks {v_cls['brick']['mAP50']:.2f}, gravel {v_cls['gravel']['mAP50']:.2f}, sand {v_cls['sand']['mAP50']:.2f}, rebar {v_cls['rebar']['mAP50']:.2f}.",
        f"<b>Materials, real-world photos.</b> On photos from outside the training sources, the trained model alone is strong on bricks and piles but weak on close-up cement bags and rebar; "
        f"a general find-by-name detector (OWLv2) is the reverse. The app combines the two: cement bags {of(comb['cement bag'])}, bricks {of(comb['brick'])}, "
        f"rebar {of(comb['rebar'])}, sand or gravel piles {of(comb['sand or gravel pile'])}, with a false alarm on {of(fa['combined'])} photos that show no material.",
        "<b>Weakest points.</b> Hi-vis jackets are often not recognised as a vest; rebar; cement bags photographed close up or tightly stacked; "
        f"and the real-world sets are small ({sizes[0]} to {sizes[-1]} photos per group), so those figures are indicative, not precise.",
    ])

    story += [P("What was evaluated", H1),
              table([["Part", "Model", "What it does"],
                     ["Safety gear", "YOLOv8s, killuminati1/construction-ppe-yolov8 (11M parameters)", "Finds each person, helmet and vest. A person with no helmet or vest box on them is a violation."],
                     ["Materials, per item", "YOLO11s trained for this project (9.4M parameters) merged with OWLv2 base (155M)", "Boxes each item and gives it a number that it keeps when moved. Taken out of the marked zone, or gone, counts as used."],
                     ["Materials, per zone", "CLIP ViT-B/16 (150M)", "Says what a drawn zone contains (a material, nothing, or something in the way) for piles and stacks."]],
                    [0.2, 0.36, 0.44]),
              Spacer(1, 4),
              P("Two kinds of test are reported. <b>Held-out photos</b> come from the same sources as the training data but were never trained on; they have hand-drawn boxes, "
                "so every item is scored. <b>Real-world photos</b> come from Wikimedia Commons, a source none of the models saw; they have no boxes, so each photo is scored as a whole: "
                "was the material in it found, and was anything reported on a photo with no material.")]

    # ---- safety gear
    story += [P("1. Safety gear", H1), P("1.1 Benchmark: 12 public models, 200 labelled photos", H2),
              P("Each model was run on the validation split of the Ultralytics Construction-PPE dataset. Its own class names were mapped onto helmet, vest and person, "
                "and scored at 50% box overlap and 0.25 confidence. F1 combines how many were found and how many detections were right.")]
    rows = [["Model", "Parameters", "Helmet F1", "Vest F1", "Person F1"]]
    for r in ppe_bench[:8]:
        repo, weight = r["model"].split(":")
        rows.append([repo + ("" if weight == "best.pt" else f" ({weight})"), f"{r['params_M']}M", r["helmet"], r["vest"], r["person"]])
    story += [table(rows, [0.5, 0.14, 0.12, 0.12, 0.12], bold_rows=(1,)),
              P("Top 8 of 12 shown, ranked by the mean of the three scores; the model in use is in bold. Every model was poor on its own no-helmet and no-vest classes "
                "(F1 0.13 to 0.60), which is why a violation is decided from the person, helmet and vest boxes instead. Some models may have trained on this dataset, which would flatter them.", SMALL)]

    story += [P("1.2 Real-world worker photos", H2),
              P(f"Eleven photos showing {PPE_TRUTH['workers']} workers, {PPE_TRUTH['helmets']} of them in helmets and {PPE_TRUTH['hi-vis']} in hi-vis jackets or coveralls "
                "(counted by hand; a twelfth photo was too dark to judge and is left out of the counts). The three best benchmark models were run through the same violation rule.")]
    story += [table([["Model", f"Workers found (of {PPE_TRUTH['workers']})", f"Helmets found (of {PPE_TRUTH['helmets']})", f"Hi-vis recognised (of {PPE_TRUTH['hi-vis']})", "Vest reported where there is none"],
                     ["killuminati1 YOLOv8s (in use)", in_use["workers"], in_use["helmets"], in_use["hi-vis"], in_use["false vest"]],
                     ["leeyunjai YOLO11s", third["workers"], third["helmets"], third["hi-vis"], third["false vest"]],
                     ["melihuzunoglu YOLO11n", old["workers"], old["helmets"], old["hi-vis"], old["false vest"]]],
                    [0.3, 0.17, 0.17, 0.18, 0.18], bold_rows=(1,)),
              Spacer(1, 4),
              P(f"The model in use finds nearly every worker, but it misses {PPE_TRUTH['helmets'] - in_use['helmets']} of the {PPE_TRUTH['helmets']} helmets, recognises hi-vis clothing "
                f"only part of the time, and reported {in_use['false vest']} vests that were not there. The smaller model was chosen first because it tied on the benchmark at a quarter of the size; "
                "these photos reversed that choice."),
              KeepTogether([sheet("rw_ppe.jpg"),
                            P("The app's verdict on the 12 real-world photos. Green: helmet and vest found. Red: something missing, named on the box. Grey: too far to judge.", SMALL)])]

    # ---- materials per item
    story += [PageBreak(), P("2. Materials, per item", H1), P("2.1 Approaches tried before training", H2),
              table([["Approach", "Result on test photos"],
                     ["Astra Vision (public model trained on cement bags, bricks, blocks, steel bar)", "Could not be loaded: custom architecture, and its source repository was deleted."],
                     ["Roboflow Universe ready-made models (4 tried)", "The largest found no material correctly in 12 photos; the best cement-bag model found a bag in 3 of 9."],
                     ["YOLOE-26 and YOLOE-11 with text prompts", "Fast, but found cement bags in at most 1 of 4 cement photos."],
                     ["Grounding DINO tiny, LLMDet tiny, MM Grounding DINO tiny", "172M parameters, about 0.35 s a frame on the server GPU, labels noisy."],
                     ["FastSAM segments, each classified with CLIP", "Boxes fragments (logos, parts of bags) and misses whole bags."],
                     ["OWLv2 base", "Boxes separate items correctly (one bag, two bags apart, three blocks). Misses items packed in a stack. Kept."]],
                    [0.45, 0.55])]

    story += [P("2.2 The trained model", H2),
              P("No public model handled stacks, so one was trained. Eight labelled datasets from Roboflow Universe (all CC BY 4.0) were merged into five classes. "
                "Polygon labels were converted to boxes; classes outside the five were dropped.")]
    story += [table([["Dataset", "Photos in it", "Used for"],
                     ["vigilantdatasder/cement_pabbles_sanddataset", "3,000", "Cement bags, sand and gravel piles on site cameras"],
                     ["bricks10/timber_brick_log_rebar", "2,208", "Bricks, each one boxed"],
                     ["lanwa-cement/bag-detection-son9k", "1,586", "Cement bags close up on a conveyor"],
                     ["convr2022/construction-item", "1,036", "Rebar piles"],
                     ["weapon-detection-dqph4/construction_material_dataset", "944", "Sand and gravel piles"],
                     ["machine-a8twz/cement-bag-detection-ncncb", "620", "Cement bags being unloaded"],
                     ["balamurugans/cement_bag_detection-0e6yn, cement-bags/bag-counter", "159", "Cement bags on conveyors"]],
                    [0.5, 0.12, 0.38]),
              P("After merging: 5,378 training photos and 1,676 held-out photos. Training boxes: cement bag 52,273, brick 21,585, gravel 2,742, sand 1,197, rebar 984. "
                "Model: YOLO11s at 800 pixels, 30 passes, about 2.5 hours on a Tesla P100.", SMALL),
              picture(training_chart()),
              P("mAP50 is the detection accuracy at 50% box overlap; mAP50-95 averages stricter overlaps. Both were still rising slowly at pass 30.", SMALL)]

    rows = [["Class", "Held-out boxes", "Precision", "Recall", "mAP50", "mAP50-95"]]
    boxes = {"cement bag": "22,263", "brick": "3,501", "rebar": "118", "sand": "550", "gravel": "1,079"}
    for c in val["classes"]:
        rows.append([c["class"], boxes[c["class"]], f"{c['precision']:.2f}", f"{c['recall']:.2f}", f"{c['mAP50']:.2f}", f"{c['mAP50_95']:.2f}"])
    rows.append(["All five", "27,511", f"{v_all['precision']:.2f}", f"{v_all['recall']:.2f}", f"{v_all['mAP50']:.2f}", f"{v_all['mAP50_95']:.2f}"])
    story += [KeepTogether([P("Held-out photos, per class", H2), table(rows, [0.22, 0.18, 0.15, 0.15, 0.15, 0.15], bold_rows=(len(rows) - 1,)),
                            P(f"Precision: of the boxes it drew, the share that were right. Recall: of the items present, the share it found. "
                              f"Rebar is weak: it finds {v_cls['rebar']['recall']:.0%} of rebar piles, from only 984 training boxes. Its rebar class is therefore not used in the app.", SMALL)])]

    story += [P("2.3 Real-world photos", H2),
              P(f"{len(rw)} photos from Wikimedia Commons, picked by hand from the search results so that each clearly shows its material; none were used in training. "
                "A photo counts as found if at least one box of the right material is drawn. The trained model is scored alone at 0.3 confidence, OWLv2 alone at 0.3, "
                "and the combined detector as the app runs it."),
              picture(realworld_chart())]
    rows = [["Photos showing", "Photos"] + [name for _, name in METHODS]]
    for g in GROUPS:
        rows.append([g, found(g, "trained")[1]] + [f"{found(g, k)[0]} found" for k, _ in METHODS])
    rows.append(["no material", fa["trained"][1]] + [f"{fa[k][0]} false alarms" for k, _ in METHODS])
    story += [table(rows, [0.28, 0.1, 0.2, 0.2, 0.22]),
              P("The same numbers as a table, plus the photos with no material in them, where any box is a false alarm (lower is better).", SMALL)]

    wrong = sum(sum(n for k, n in r["combined"].items() if k not in r["accept"]) for r in rw if r["expected"] == "cement bag")
    story += bullets([
        "<b>The two detectors fail on different things</b>, which is why combining them beats either alone. The trained model knows the scenes it was trained on "
        "(site cameras, conveyors, brick stacks); OWLv2 knows what a cement bag or rebar looks like in general but cannot separate items in a stack.",
        f"<b>False alarms from the trained model are all sand or gravel on bare ground</b> ({of(fa['trained'])} photos at 0.3 confidence). "
        "Raising its sand and gravel threshold to 0.6 brings that down to the level of OWLv2 at the cost of some piles; the app uses 0.6 for those two classes, 0.5 for bricks and 0.4 for cement bags.",
        f"<b>Stacked cement bags can be mistaken for bricks.</b> Across the 12 cement photos the combined detector drew {wrong} boxes of the wrong material, most of them 'brick' on one pallet of bags.",
    ])
    rows = [["Trained model alone, confidence at least", "Cement bag", "Brick", "Rebar", "Sand or gravel pile", "False alarms"]]
    for th in (0.3, 0.4, 0.5, 0.6, 0.7):
        line = [f"{th:.1f}"]
        for g in GROUPS:
            rs = [r for r in rw_conf if r["expected"] == g]
            line.append(f"{sum(any(c >= th for k in r['accept'] for c in r['conf'].get(k, [])) for r in rs)} of {len(rs)}")
        rs = [r for r in rw_conf if r["expected"] == "nothing"]
        line.append(f"{sum(any(c >= th for v in r['conf'].values() for c in v) for r in rs)} of {len(rs)}")
        rows.append(line)
    story += [Spacer(1, 4), table(rows, [0.3, 0.14, 0.12, 0.12, 0.18, 0.14]),
              P("How the trained model's results move with the confidence threshold. Bricks are found with high confidence at every setting.", SMALL)]

    story += [P("Examples from the real-world test (combined detector)", H2),
              KeepTogether([sheet("rw_brick.jpg", 2), P("Brick photos. The counts in each title bar are the boxes drawn.", SMALL)]), Spacer(1, 6),
              KeepTogether([sheet("rw_cement_bag.jpg", 3), P("Cement bag photos.", SMALL)]), Spacer(1, 6),
              KeepTogether([sheet("rw_sand_or_gravel_pile.jpg", 2), P("Sand and gravel pile photos.", SMALL)])]

    # ---- zone, identity, speed
    story += [P("3. Materials, per zone", H1),
              P("For piles, the user draws a zone and the crop is classified against text descriptions (cement bags, bricks, concrete blocks, steel rebar, sand, empty, something in the way). "
                "It needs no training. Tested on 32 photos: 24 of materials and 8 of empty ground, the centre of each photo standing in for a zone."),
              table([["Model", "Correct (of 32)", "Time per zone, server GPU", "Time per zone, CPU"],
                     ["CLIP ViT-B/16 (in use)", "28", "0.02 s", "0.28 s"],
                     ["SigLIP2 base", "26", "0.02 s", "0.29 s"],
                     ["CLIP ViT-B/32", "23", "0.02 s", "0.10 s"]], [0.34, 0.2, 0.25, 0.21], bold_rows=(1,)),
              P("Several of the four misses were photos that did not really show their label. Text-prompted detectors were also tried for this job and were worse (section 2.1).", SMALL)]

    story += [P("4. Item identity and used / unused", H1),
              P("This part is rules, not a model, so it is checked with tests (test_logic.py, all passing) and one scripted scenario on a real photo:")]
    story += bullets([
        "Two bags get numbers 1 and 2. A bag moved elsewhere keeps its number: it is matched on appearance (CLIP similarity of at least 0.7, same label) among items that are no longer where they were.",
        "With a zone drawn, an item taken out of the zone is marked used and keeps its number; put back, it is present again. Something that was never in the zone is not counted.",
        "In live video nothing changes state until three frames in a row agree, so a flicker or a passer-by does not mark an item used.",
        "Checked on a two-bag photo: with a zone around both bags, moving bag 1 out gave bag 1 used, bag 2 present, and no third item.",
    ])
    story += [P("Limit: identity is by appearance, so two identical bags cannot be told apart. The 0.7 threshold was set from 9 items, and the moved-bag scenario used an edited photo, not footage.", SMALL)]

    story += [P("5. Speed", H1),
              table([["Where", "Safety gear, per frame", "Materials, per frame"],
                     ["Laptop GPU (NVIDIA T500, 4 GB)", "0.06 s", "2.9 s"],
                     ["Laptop CPU only (8 threads)", "0.19 s", "8.3 s"]], [0.4, 0.3, 0.3]),
              P(f"Measured through the app's own endpoints. Almost all of the materials time is OWLv2: on the server GPU (Tesla P100) the trained model takes about {med('trained_ms')} ms a photo "
                f"and OWLv2 about {med('owlv2_ms')} ms. Running the trained model alone would be roughly as fast as safety gear, at the cost of close-up cement bags and rebar.", SMALL)]

    story += [P("6. Limits and what would improve them", H1)]
    story += bullets([
        f"<b>Small real-world sets.</b> {sizes[0]} to {sizes[-1]} photos per group, web photos rather than site footage, scored per photo. Recording and labelling a few hundred frames from the actual site camera would give trustworthy numbers and better training data.",
        "<b>Hi-vis clothing.</b> The safety-gear model was trained on vests; jackets and coveralls are often missed, which raises false violations.",
        "<b>Rebar and close-up cement bags.</b> Too few training examples (rebar) or the wrong viewpoint (bags). More labelled photos of both would let the trained model replace OWLv2, making materials about as fast as safety gear.",
        "<b>Bare ground read as sand or gravel.</b> Controlled by a higher threshold today; examples of bare ground in training would address it properly.",
        "<b>People cut off by the frame edge</b> read as having no helmet, and people small in the frame are reported as too far to judge rather than checked.",
    ])

    story += [P("How to reproduce", H1),
              P("Scripts are in bench/: bench_ppe.py (section 1.1), roboflow.py and train_materials.py (2.2), eval_realworld.py (1.2, 2.3), bench_items.py and bench_openvocab.py (2.1), "
                "bench_zone_clip.py (3), make_report.py (this document). The numbers in this report are read from bench/results/ and bench/ppe_results.json.", SMALL)]

    OUT.parent.mkdir(exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                            title="Model evaluation - safety gear and material detection", author="Team FAB")

    def footer(canvas, d):
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.drawString(2 * cm, 1 * cm, "Smart Construction Site Monitoring System - model evaluation")
        canvas.drawRightString(A4[0] - 2 * cm, 1 * cm, f"Page {d.page}")

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print("wrote", OUT, round(OUT.stat().st_size / 1e6, 2), "MB")


if __name__ == "__main__":
    build()
