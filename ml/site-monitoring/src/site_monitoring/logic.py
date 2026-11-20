"""Decision rules that sit on top of the models. No model code here, so it is cheap to test."""

DEBOUNCE = 3  # a zone must show the same new content this many frames in a row before its state flips


def ppe_report(dets, min_height=0):
    """dets: [{"label": "person"|"helmet"|"vest", "box": [x1, y1, x2, y2], "conf": float}]
    Returns one entry per person saying which gear is on them. People shorter than min_height
    pixels are reported as too_far instead of judged: their gear is too small to detect.

    Violations come from "person with no helmet/vest attached", not from the models' own
    NO-helmet / NO-vest classes: those scored F1 0.13-0.6 in bench/ppe_results.json.
    """
    taken, people = set(), []
    # smallest person first, so in a crowd a helmet goes to the tightest box that contains it
    for p in sorted((d for d in dets if d["label"] == "person"), key=lambda d: (d["box"][2] - d["box"][0]) * (d["box"][3] - d["box"][1])):
        x1, y1, x2, y2 = p["box"]
        h = y2 - y1

        def has(label, top, bottom):
            for i, d in enumerate(dets):
                cx, cy = (d["box"][0] + d["box"][2]) / 2, (d["box"][1] + d["box"][3]) / 2
                if d["label"] == label and i not in taken and x1 <= cx <= x2 and y1 + top * h <= cy <= y1 + bottom * h:
                    taken.add(i)
                    return True
            return False

        # shortcut: a person whose head is cut off by the frame edge reads as "no helmet";
        # upgrade to pose keypoints (is the head visible?) if that shows up on real footage
        gear = {"helmet": has("helmet", -0.1, 0.4), "vest": has("vest", 0.1, 0.9)}
        too_far = h < min_height
        people.append({"box": p["box"], "conf": p.get("conf"), **gear, "too_far": too_far,
                       "missing": [] if too_far else [g for g, ok in gear.items() if not ok]})
    return people


def new_zone():
    return {"status": "empty", "material": None, "seen": None, "pending": None, "streak": 0}


def update_zone(z, label, confirm=DEBOUNCE):
    """Feed one frame's label for a zone ("empty", "other", or a material name); returns the zone.
    status: "empty" (nothing has arrived yet) -> "present" -> "used" (it was here, now it is gone).
    confirm: frames in a row needed to change state; 1 suits deliberate single photos, 3 suits live video.
    """
    if label == "other" or label == z["seen"]:  # "other" = person/vehicle in the way: keep the last known state
        z["pending"], z["streak"] = None, 0
        return z
    z["streak"] = z["streak"] + 1 if label == z["pending"] else 1
    z["pending"] = label
    if z["seen"] is None or z["streak"] >= confirm:  # the first look counts immediately (single-photo use)
        z["seen"], z["pending"], z["streak"] = label, None, 0
        if label == "empty":
            z["status"] = "used" if z["material"] else "empty"
        else:
            z["status"], z["material"] = "present", label
    return z


def iou(a, b):
    inter = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter or 1)


# shortcut: 0.7 comes from 9 items re-framed by hand (same item 0.75-0.98, different items median 0.7,
# bench notes in README); look-alike items cannot be told apart by looks. Tune on real site footage.
REID_SIM = 0.7


def same_item(d, it):
    """How sure we are that detection d is the known item `it` seen somewhere else (0-1)."""
    if d["label"] != it["label"]:
        return 0.0
    if d.get("emb") is None or it.get("emb") is None:
        return 1.0
    return float((d["emb"] * it["emb"]).sum())  # cosine similarity of two unit vectors


def update_items(items, dets, confirm=DEBOUNCE, zones=()):
    """Give each detected item an identity that lasts across frames.
    items: the session's list, changed in place: {"id", "label", "box", "status", "outside", "hits", "missed", "emb"}
           status: "pending" (seen, not yet confirmed, no id) -> "present" -> "used" (it is no longer visible).
           outside: it is visible but has been taken out of every zone (callers treat that as used too).
    dets:  this frame's [{"label", "box", "conf", "emb" (optional unit vector of what it looks like)}].
    zones: pixel boxes of the marked storage areas; none means the whole picture is the storage area.

    An item is first matched by position (IoU >= 0.3). A newly confirmed detection that matches nothing by
    position takes over the id of the best look-alike among known items that are not where they were, so an
    item that is moved keeps its number. Something that shows up outside the zones and matches no known item
    is not stock and gets no id. State changes need `confirm` frames in a row.
    """
    def inside(box):
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        return not zones or any(z[0] <= cx <= z[2] and z[1] <= cy <= z[3] for z in zones)

    matched, taken = [], set()  # (item, detection) pairs; ids of the items in them
    unmatched = lambda: [it for it in items if id(it) not in taken]
    for d in sorted(dets, key=lambda d: -d["conf"]):  # 1) match by position first, for every detection
        best = max(unmatched(), key=lambda it: iou(it["box"], d["box"]), default=None)
        if best is None or iou(best["box"], d["box"]) < 0.3:
            best = {"id": None, "label": d["label"], "box": d["box"], "status": "pending", "hits": 0, "missed": 0}
            items.append(best)
        matched.append((best, d))
        taken.add(id(best))
        best.update(box=d["box"], emb=d.get("emb"), hits=best["hits"] + 1, missed=0)
    for best, d in matched:  # 2) only then confirm, so a moved item cannot take the id of one that is still in place
        if best["status"] == "present" or best["hits"] < confirm:
            continue
        if best["id"] is None:  # newly confirmed: a known item that moved, or a new one?
            old = max((it for it in unmatched() if it["id"]), key=lambda it: same_item(d, it), default=None)
            if old and same_item(d, old) >= REID_SIM:
                best["id"] = old["id"]
                items[:] = [it for it in items if it is not old]
            elif inside(d["box"]):
                best["id"] = max((it["id"] or 0 for it in items), default=0) + 1
            else:
                continue  # never was in a zone: not stock
        best.update(status="present", label=d["label"])
    for it in unmatched():
        it.update(hits=0, missed=it["missed"] + 1)
        if it["status"] == "present" and it["missed"] >= confirm:
            it["status"] = "used"
    items[:] = [it for it in items if it["status"] != "pending" or it["hits"]]  # unconfirmed and not seen this frame: forget it
    for it in items:
        it["outside"] = not inside(it["box"])
    return items
