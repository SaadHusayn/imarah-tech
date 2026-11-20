"""Run:  .venv/bin/python test_logic.py   (or pytest)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from site_monitoring.logic import DEBOUNCE, new_zone, ppe_report, update_items, update_zone  # noqa: E402


def det(label, x1, y1, x2, y2):
    return {"label": label, "box": [x1, y1, x2, y2], "conf": 0.9}


def test_ppe():
    people = ppe_report([
        det("person", 0, 0, 100, 300), det("helmet", 30, -5, 70, 35), det("vest", 20, 80, 80, 180),  # fully equipped
        det("person", 200, 0, 300, 300), det("vest", 220, 80, 280, 180),                              # no helmet
        det("person", 400, 0, 500, 300), det("helmet", 430, 250, 470, 290),                           # helmet held at knee height
    ])
    by_x = {p["box"][0]: p["missing"] for p in people}
    assert by_x == {0: [], 200: ["helmet"], 400: ["helmet", "vest"]}, by_x
    # one helmet cannot cover two overlapping people
    crowd = ppe_report([det("person", 0, 0, 100, 300), det("person", 10, 0, 120, 320), det("helmet", 40, 0, 80, 40)])
    assert sum(p["helmet"] for p in crowd) == 1
    assert ppe_report([det("helmet", 0, 0, 10, 10)]) == []
    far = ppe_report([det("person", 0, 0, 10, 30)], min_height=60)[0]
    assert far["too_far"] and far["missing"] == []      # too small to judge is not a violation


def test_zone():
    z = update_zone(new_zone(), "empty")
    assert z["status"] == "empty"                      # nothing delivered yet is not "used"
    for _ in range(DEBOUNCE):
        update_zone(z, "cement bags")
    assert (z["status"], z["material"]) == ("present", "cement bags")
    update_zone(z, "empty"); update_zone(z, "other"); update_zone(z, "empty")
    assert z["status"] == "present"                    # a flicker or a passer-by does not flip it
    for _ in range(DEBOUNCE):
        update_zone(z, "empty")
    assert (z["status"], z["material"]) == ("used", "cement bags")
    for _ in range(DEBOUNCE):
        update_zone(z, "bricks")
    assert (z["status"], z["material"]) == ("present", "bricks")  # restocked
    assert update_zone(new_zone(), "sand")["status"] == "present"  # single photo: first look counts
    z = update_zone(new_zone(), "sand")
    assert update_zone(z, "empty", confirm=1)["status"] == "used"  # before/after photos: one look is enough


def test_items():
    bag_a, bag_b = det("cement bags", 0, 0, 100, 60), det("cement bags", 200, 0, 300, 60)
    items = update_items([], [bag_a, bag_b], confirm=1)
    assert [(i["id"], i["status"]) for i in items] == [(1, "present"), (2, "present")]     # two bags, two identities
    update_items(items, [det("cement bags", 205, 2, 303, 61)], confirm=1)                  # bag A taken away, B barely moved
    assert [(i["id"], i["status"]) for i in items] == [(1, "used"), (2, "present")]
    update_items(items, [bag_a, bag_b], confirm=1)
    assert [(i["id"], i["status"]) for i in items] == [(1, "present"), (2, "present")]     # restocked in the same spot keeps its id

    moved = update_items([], [bag_a, bag_b], confirm=1)
    update_items(moved, [det("cement bags", 500, 300, 600, 360), bag_b], confirm=1)        # bag A carried somewhere else
    swapped = update_items([], [bag_b, bag_a], confirm=1)                                  # here bag B is id 1
    update_items(swapped, [det("cement bags", 500, 300, 600, 360), bag_b], confirm=1)      # A moves; B, still in place, keeps its id
    assert next(i["id"] for i in swapped if i["box"][0] == 200) == 1
    assert [(i["id"], i["status"], i["box"][0]) for i in sorted(moved, key=lambda i: i["id"])] == [(1, "present", 500), (2, "present", 200)]

    zone = [[0, 0, 320, 100]]                                                              # marked storage area
    z = update_items([], [bag_a, bag_b, det("cement bags", 500, 300, 600, 360)], confirm=1, zones=zone)
    assert sorted(i["id"] for i in z if i["id"]) == [1, 2]                                 # the one outside the zone is not stock
    update_items(z, [det("cement bags", 400, 300, 500, 360), bag_b, det("cement bags", 500, 300, 600, 360)], confirm=1, zones=zone)
    a = next(i for i in z if i["id"] == 1)
    assert a["outside"] and a["box"][0] == 400 and len([i for i in z if i["id"]]) == 2     # taken out of the zone: same id, flagged outside
    different = update_items([], [bag_a], confirm=1)
    update_items(different, [det("bricks", 500, 300, 600, 360)], confirm=1)
    assert sorted((i["id"], i["label"], i["status"]) for i in different) == [(1, "cement bags", "used"), (2, "bricks", "present")]

    live = []
    update_items(live, [bag_a])
    assert [i["status"] for i in live] == ["pending"]                                      # live video: one frame is not enough
    update_items(live, [])
    assert live == []                                                                      # a one-frame false alarm leaves no item
    for _ in range(DEBOUNCE):
        update_items(live, [bag_a])
    update_items(live, []); update_items(live, [bag_a]); update_items(live, [])
    assert [(i["id"], i["status"]) for i in live] == [(1, "present")]                      # a flicker does not mark it used
    for _ in range(DEBOUNCE):
        update_items(live, [])
    assert live[0]["status"] == "used"


if __name__ == "__main__":
    test_ppe()
    test_zone()
    test_items()
    print("ok")
