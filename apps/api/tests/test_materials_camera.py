"""Materials camera (Phase 8, D-062/D-063): zones, observations → suggestions → confirm/dismiss."""

import io
import json
import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.common.enums import Role
from tests.helpers import API, add_members, create_project, make_user, signup

CV = f"{API}/integrations/cv"
CAM = "station-01-materials"


def _jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (160, 120), (90, 90, 90)).save(buf, format="JPEG")
    return buf.getvalue()


def _setup(client: TestClient):  # type: ignore[no-untyped-def]
    oa = signup(client)
    p = create_project(client, oa)
    r = client.post(
        f"{API}/cv-devices", headers=oa.headers, json={"name": "Laptop", "project_ids": [p["id"]]}
    )
    assert r.status_code == 201, r.text
    return oa, p, {"X-API-Key": r.json()["api_key"]}


def _material(client: TestClient, actor, **kw):  # type: ignore[no-untyped-def]
    body = {"name": "OPC Cement", "category": "cement", "unit": "bag"} | kw
    r = client.post(f"{API}/materials", headers=actor.headers, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _receive(client: TestClient, actor, pid: str, mid: str, qty: str) -> None:  # type: ignore[no-untyped-def]
    r = client.post(
        f"{API}/projects/{pid}/material-transactions",
        headers=actor.headers,
        json={"type": "received", "material_id": mid, "quantity": qty, "txn_date": "2026-11-10"},
    )
    assert r.status_code == 201, r.text


def _observe(client: TestClient, key: dict, pid: str, *, snapshot: bool = True, **kw):  # type: ignore[no-untyped-def,type-arg]
    ev = {
        "event_id": str(uuid.uuid4()),
        "project_id": pid,
        "camera_id": CAM,
        "observed_at": datetime.now(UTC).isoformat(),
        "mode": "accurate",
        "counts": [{"label": "cement bags", "present": 4, "used": 2}],
        "zones": [],
        "used": [],
    } | kw
    files = {"snapshot": ("s.jpg", _jpeg(), "image/jpeg")} if snapshot else None
    return client.post(
        f"{CV}/material-observations", headers=key, data={"event": json.dumps(ev)}, files=files
    ), ev


def test_camera_label_on_material_and_config(client: TestClient) -> None:
    oa, _p, key = _setup(client)
    m = _material(client, oa, cv_label="  Cement   BAGS ", cv_units_per_item="1")
    assert m["cv_label"] == "cement bags" and m["cv_units_per_item"] == "1.000"
    plain = _material(client, oa, name="Sand", category="aggregate", unit="cft")
    assert plain["cv_label"] is None and plain["cv_units_per_item"] == "1.000"
    r = client.patch(
        f"{API}/materials/{plain['id']}", headers=oa.headers, json={"cv_label": "sand"}
    )
    assert r.json()["cv_label"] == "sand"
    cfg = client.get(f"{CV}/config", headers=key).json()
    labels = {x["name"]: x["cv_label"] for x in cfg["projects"][0]["materials"]}
    assert labels == {"OPC Cement": "cement bags", "Sand": "sand"}


def test_zones_replace_and_validation(client: TestClient) -> None:
    oa, p, key = _setup(client)
    m = _material(client, oa)
    url = f"{CV}/projects/{p['id']}/material-zones?camera_id={CAM}"
    assert client.get(url, headers=key).json() == []
    zones = [
        {
            "zone_key": "Z1",
            "name": "Cement store",
            "box": [0.1, 0.1, 0.5, 0.6],
            "material_id": m["id"],
        },
        {"zone_key": "Z2", "name": "Yard", "box": [0.5, 0.2, 0.9, 0.9]},
    ]
    r = client.put(url, headers=key, json={"zones": zones})
    assert r.status_code == 200, r.text
    assert [(z["zone_key"], z["material_name"]) for z in r.json()] == [
        ("Z1", "OPC Cement"),
        ("Z2", None),
    ]
    r = client.put(url, headers=key, json={"zones": zones[:1]})
    assert [z["zone_key"] for z in r.json()] == ["Z1"]
    bad = {"zone_key": "Z3", "name": "x", "box": [0.5, 0.5, 0.4, 0.9]}
    assert client.put(url, headers=key, json={"zones": [bad]}).status_code == 422
    dup = client.put(url, headers=key, json={"zones": [zones[1], zones[1]]})
    assert dup.status_code == 400 and dup.json()["error"]["code"] == "DUPLICATE_ZONE"
    foreign = signup(client, company="Other")
    fm = _material(client, foreign)
    r = client.put(url, headers=key, json={"zones": [zones[1] | {"material_id": fm["id"]}]})
    assert r.status_code == 404
    other = create_project(client, oa)
    assert (
        client.get(
            f"{CV}/projects/{other['id']}/material-zones?camera_id={CAM}", headers=key
        ).status_code
        == 403
    )


def test_observation_suggests_and_confirm_moves_ledger(client: TestClient, db: Session) -> None:
    oa, p, key = _setup(client)
    cement = _material(client, oa, cv_label="cement bags")
    sand = _material(client, oa, name="Sand", category="aggregate", unit="cft")
    _receive(client, oa, p["id"], cement["id"], "10")
    url = f"{CV}/projects/{p['id']}/material-zones?camera_id={CAM}"
    client.put(
        url,
        headers=key,
        json={
            "zones": [
                {
                    "zone_key": "Z1",
                    "name": "Sand bay",
                    "box": [0, 0, 0.5, 0.5],
                    "material_id": sand["id"],
                }
            ]
        },
    )
    r, ev = _observe(
        client,
        key,
        p["id"],
        zones=[{"zone_key": "Z1", "sees": "empty", "status": "used", "label": "sand"}],
        used=[
            {"kind": "items", "label": "cement bags", "count": 2, "item_ids": [3, 4]},
            {"kind": "zone", "label": "sand", "zone_key": "Z1"},
            {"kind": "items", "label": "steel rebar", "count": 1},  # not linked: no suggestion
        ],
    )
    assert r.status_code == 201, r.text
    assert r.json() == {"event_id": ev["event_id"], "status": "accepted", "suggestions": 2}
    dup = client.post(f"{CV}/material-observations", headers=key, data={"event": json.dumps(ev)})
    assert dup.status_code == 200 and dup.json()["status"] == "duplicate"

    sugs = client.get(
        f"{API}/projects/{p['id']}/material-suggestions?status=pending", headers=oa.headers
    ).json()
    assert sugs["total"] == 2
    by = {s["material_name"]: s for s in sugs["items"]}
    assert by["OPC Cement"]["suggested_qty"] == "2.000" and by["OPC Cement"]["items_count"] == 2
    assert by["Sand"]["suggested_qty"] is None and by["Sand"]["zone_name"] == "Sand bay"
    assert by["OPC Cement"]["snapshot_url"]

    view = client.get(f"{API}/projects/{p['id']}/materials-camera", headers=oa.headers).json()
    row = view["rows"][0]
    assert (row["label"], row["camera_present"], row["ledger_balance"]) == (
        "cement bags",
        4,
        "10.000",
    )
    assert view["zones"][0]["status"] == "used" and view["pending_suggestions"] == 2

    notes = client.get(f"{API}/notifications", headers=oa.headers).json()["items"]
    assert sum(n["type"] == "material_suggestion" for n in notes) == 2

    sid = by["OPC Cement"]["id"]
    base = f"{API}/projects/{p['id']}/material-suggestions/{sid}"
    r = client.post(
        f"{base}/confirm", headers=oa.headers, json={"quantity": "2", "txn_date": "2026-11-11"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "confirmed" and r.json()["transaction_id"]
    stock = client.get(f"{API}/projects/{p['id']}/stock", headers=oa.headers).json()
    bal = next(x for x in stock["rows"] if x["material_id"] == cement["id"])["balance"]
    assert bal == "8.000"
    again = client.post(
        f"{base}/confirm", headers=oa.headers, json={"quantity": "2", "txn_date": "2026-11-11"}
    )
    assert again.status_code == 409 and again.json()["error"]["code"] == "SUGGESTION_DECIDED"

    sand_id = by["Sand"]["id"]
    r = client.post(
        f"{API}/projects/{p['id']}/material-suggestions/{sand_id}/dismiss", headers=oa.headers
    )
    assert r.json()["status"] == "dismissed"


def test_confirm_respects_ledger_rules_and_roles(client: TestClient, db: Session) -> None:
    oa, p, key = _setup(client)
    cement = _material(client, oa, cv_label="cement bags", cv_units_per_item="0.5")
    r, _ = _observe(
        client,
        key,
        p["id"],
        snapshot=False,
        used=[{"kind": "items", "label": "cement bags", "count": 3}],
    )
    assert r.json()["suggestions"] == 1
    sugs = client.get(f"{API}/projects/{p['id']}/material-suggestions", headers=oa.headers).json()
    s = sugs["items"][0]
    assert s["suggested_qty"] == "1.500" and s["snapshot_url"] is None
    base = f"{API}/projects/{p['id']}/material-suggestions/{s['id']}"
    # no stock yet: the normal negative-stock guard applies and nothing is decided
    r = client.post(
        f"{base}/confirm", headers=oa.headers, json={"quantity": "1.5", "txn_date": "2026-11-11"}
    )
    assert r.status_code in (409, 422), r.text
    assert (
        client.get(
            f"{API}/projects/{p['id']}/material-suggestions?status=pending", headers=oa.headers
        ).json()["total"]
        == 1
    )

    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    db.commit()
    assert (
        client.get(f"{API}/projects/{p['id']}/material-suggestions", headers=sm.headers).status_code
        == 404
    )
    add_members(client, oa, p["id"], sm.user_id, vw.user_id)
    assert (
        client.get(f"{API}/projects/{p['id']}/material-suggestions", headers=sm.headers).status_code
        == 200
    )
    assert (
        client.get(f"{API}/projects/{p['id']}/material-suggestions", headers=vw.headers).status_code
        == 403
    )
    assert (
        client.get(f"{API}/projects/{p['id']}/materials-camera", headers=vw.headers).status_code
        == 403
    )
    assert client.post(f"{base}/dismiss", headers=vw.headers).status_code == 403
    _receive(client, oa, p["id"], cement["id"], "5")
    r = client.post(
        f"{base}/confirm", headers=sm.headers, json={"quantity": "1.5", "txn_date": "2026-11-11"}
    )
    assert r.status_code == 200 and r.json()["decided_by_name"]

    other = signup(client, company="Other")
    assert (
        client.get(f"{API}/projects/{p['id']}/materials-camera", headers=other.headers).status_code
        == 404
    )
    assert client.post(f"{base}/dismiss", headers=other.headers).status_code == 404


def test_observation_rejects_bad_window_and_project(client: TestClient) -> None:
    oa, p, key = _setup(client)
    old = (datetime.now(UTC) - timedelta(days=8)).isoformat()
    r, _ = _observe(client, key, p["id"], observed_at=old)
    assert r.status_code == 400 and r.json()["error"]["code"] == "INVALID_TIMESTAMP"
    other = create_project(client, oa)
    r, _ = _observe(client, key, other["id"])
    assert r.status_code == 403
    r = client.post(f"{CV}/material-observations", headers=key, data={"event": "{}"})
    assert r.status_code == 422


def test_materials_camera_is_tenant_isolated(client: TestClient) -> None:
    oa, p, key = _setup(client)
    _material(client, oa, cv_label="cement bags")
    _observe(client, key, p["id"], used=[{"kind": "items", "label": "cement bags", "count": 1}])
    sid = client.get(f"{API}/projects/{p['id']}/material-suggestions", headers=oa.headers).json()[
        "items"
    ][0]["id"]
    ob, pb, key_b = _setup(client)  # another org with its own device
    zones = f"{CV}/projects/{p['id']}/material-zones?camera_id={CAM}"
    assert client.get(zones, headers=key_b).status_code == 403
    assert client.put(zones, headers=key_b, json={"zones": []}).status_code == 403
    r, _ = _observe(client, key_b, p["id"])
    assert r.status_code == 403
    base = f"{API}/projects/{p['id']}"
    assert client.get(f"{base}/materials-camera", headers=ob.headers).status_code == 404
    assert client.get(f"{base}/material-suggestions", headers=ob.headers).status_code == 404
    body = {"quantity": "1", "txn_date": "2026-11-11"}
    r = client.post(f"{base}/material-suggestions/{sid}/confirm", headers=ob.headers, json=body)
    assert r.status_code == 404
    # B's own project: A's suggestion id is unknown there
    r = client.post(
        f"{API}/projects/{pb['id']}/material-suggestions/{sid}/dismiss", headers=ob.headers
    )
    assert r.status_code == 404
