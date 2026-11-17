from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.common.enums import Role
from tests.helpers import API, add_members, create_project, make_user, signup


def _material(client: TestClient, actor, **kw):  # type: ignore[no-untyped-def]
    body = {
        "name": "OPC Cement",
        "category": "cement",
        "unit": "bag",
        "default_unit_price": "1300",
    } | kw
    r = client.post(f"{API}/materials", headers=actor.headers, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _txn(client: TestClient, actor, project_id: str, **kw):  # type: ignore[no-untyped-def]
    return client.post(
        f"{API}/projects/{project_id}/material-transactions",
        headers=actor.headers,
        json={"txn_date": "2026-11-10"} | kw,
    )


def _row(client: TestClient, actor, project_id: str, material_id: str) -> dict:  # type: ignore[type-arg]
    stock = client.get(f"{API}/projects/{project_id}/stock", headers=actor.headers).json()
    return next(r for r in stock["rows"] if r["material_id"] == material_id)


def test_catalog_rules(client: TestClient, db: Session) -> None:
    oa = signup(client)
    _material(client, oa)
    dup = client.post(
        f"{API}/materials",
        headers=oa.headers,
        json={"name": "opc cement", "category": "cement", "unit": "bag"},
    )
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "MATERIAL_EXISTS"
    _material(client, oa, name="OPC Cement", unit="kg")  # same name, other unit is fine
    vw = make_user(db, oa.org_id, Role.VIEWER)
    assert client.get(f"{API}/materials", headers=vw.headers).status_code == 200
    assert (
        client.post(
            f"{API}/materials",
            headers=vw.headers,
            json={"name": "x", "category": "sand", "unit": "cft"},
        ).status_code
        == 403
    )


def test_ledger_balances_cost_and_negative_guard(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa, budget="1000000")
    m = _material(client, oa)
    sup = client.post(
        f"{API}/suppliers", headers=oa.headers, json={"name": "Lucky Traders", "phone": "021-111"}
    ).json()
    ms = client.post(
        f"{API}/projects/{p['id']}/milestones",
        headers=oa.headers,
        json={"name": "M", "weight_pct": "10"},
    ).json()
    task = client.post(
        f"{API}/projects/{p['id']}/tasks",
        headers=oa.headers,
        json={"milestone_id": ms["id"], "name": "Slab"},
    ).json()

    r = _txn(
        client,
        oa,
        p["id"],
        type="received",
        material_id=m["id"],
        quantity="200",
        unit_price="1250",
        supplier_id=sup["id"],
        challan_no="CH-9",
    )
    assert r.status_code == 201, r.text
    assert (
        r.json()[0]["total_cost"] == "250000.00" and r.json()[0]["supplier_name"] == "Lucky Traders"
    )
    assert (
        _txn(
            client,
            oa,
            p["id"],
            type="consumed",
            material_id=m["id"],
            quantity="50",
            task_id=task["id"],
        ).json()[0]["task_name"]
        == "Slab"
    )

    too_much = _txn(client, oa, p["id"], type="consumed", material_id=m["id"], quantity="500")
    assert too_much.status_code == 409
    assert too_much.json()["error"]["code"] == "STOCK_NEGATIVE"
    assert too_much.json()["error"]["details"]["available"] == "150.000"

    ret = _txn(
        client,
        oa,
        p["id"],
        type="returned",
        material_id=m["id"],
        quantity="10",
        supplier_id=sup["id"],
    )
    assert ret.json()[0]["unit_price"] == "1250.00"  # valued at average cost
    adj = _txn(
        client,
        oa,
        p["id"],
        type="adjusted",
        material_id=m["id"],
        quantity="5",
        direction="decrease",
        reason="bags torn",
    )
    assert adj.status_code == 201
    no_reason = _txn(
        client,
        oa,
        p["id"],
        type="adjusted",
        material_id=m["id"],
        quantity="5",
        direction="decrease",
    )
    assert no_reason.status_code == 422

    row = _row(client, oa, p["id"], m["id"])
    assert (
        row["balance"] == "135.000"
        and row["received_qty"] == "200.000"
        and row["consumed_qty"] == "50.000"
    )
    assert row["cost_to_date"] == "237500.00" and row["avg_unit_cost"] == "1250.00"
    stock = client.get(f"{API}/projects/{p['id']}/stock", headers=oa.headers).json()
    assert stock["material_cost"] == "237500.00" and stock["cost_pct_of_budget"] == "23.8"
    ledger = client.get(
        f"{API}/projects/{p['id']}/material-transactions", headers=oa.headers
    ).json()
    assert ledger["total"] == 4  # the rejected consumption left no trace


def test_default_price_used_when_missing(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    m = _material(client, oa, default_unit_price="900")
    r = _txn(client, oa, p["id"], type="received", material_id=m["id"], quantity="10")
    assert r.json()[0]["unit_price"] == "900.00" and r.json()[0]["total_cost"] == "9000.00"


def test_transfer_moves_stock_and_value(client: TestClient) -> None:
    oa = signup(client)
    a = create_project(client, oa)
    b = create_project(client, oa)
    m = _material(client, oa)
    _txn(
        client, oa, a["id"], type="received", material_id=m["id"], quantity="100", unit_price="1000"
    )
    same = _txn(
        client,
        oa,
        a["id"],
        type="transfer",
        material_id=m["id"],
        quantity="10",
        to_project_id=a["id"],
    )
    assert same.json()["error"]["code"] == "SAME_PROJECT"
    over = _txn(
        client,
        oa,
        a["id"],
        type="transfer",
        material_id=m["id"],
        quantity="1000",
        to_project_id=b["id"],
    )
    assert over.status_code == 409
    assert client.get(f"{API}/projects/{b['id']}/stock", headers=oa.headers).json()["rows"] == []

    r = _txn(
        client,
        oa,
        a["id"],
        type="transfer",
        material_id=m["id"],
        quantity="30",
        to_project_id=b["id"],
    )
    assert r.status_code == 201
    out, inn = r.json()
    assert (
        out["type"] == "transfer_out"
        and inn["type"] == "transfer_in"
        and inn["project_id"] == b["id"]
    )
    assert _row(client, oa, a["id"], m["id"])["balance"] == "70.000"
    b_row = _row(client, oa, b["id"], m["id"])
    assert b_row["balance"] == "30.000" and b_row["cost_to_date"] == "30000.00"
    assert _row(client, oa, a["id"], m["id"])["cost_to_date"] == "70000.00"


def test_plans_variance_and_low_stock(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    m = _material(client, oa, reorder_level="20")
    _txn(
        client, oa, p["id"], type="received", material_id=m["id"], quantity="100", unit_price="1000"
    )
    _txn(client, oa, p["id"], type="consumed", material_id=m["id"], quantity="90")
    row = _row(client, oa, p["id"], m["id"])
    assert row["low_stock"] is True and row["reorder_level"] == "20.000"  # catalog default
    view = client.put(
        f"{API}/projects/{p['id']}/material-plans",
        headers=oa.headers,
        json={"items": [{"material_id": m["id"], "planned_qty": "80", "reorder_level": "5"}]},
    ).json()
    row = next(r for r in view["rows"] if r["material_id"] == m["id"])
    assert row["over_plan"] is True and row["used_pct_of_plan"] == "112.5"
    assert row["low_stock"] is False and view["low_stock_count"] == 0  # project override wins


def test_date_and_task_rules(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    other = create_project(client, oa)
    m = _material(client, oa)
    assert (
        _txn(
            client,
            oa,
            p["id"],
            type="received",
            material_id=m["id"],
            quantity="1",
            txn_date="2099-01-01",
        ).json()["error"]["code"]
        == "FUTURE_DATE"
    )
    ms = client.post(
        f"{API}/projects/{other['id']}/milestones",
        headers=oa.headers,
        json={"name": "M", "weight_pct": "10"},
    ).json()
    task = client.post(
        f"{API}/projects/{other['id']}/tasks",
        headers=oa.headers,
        json={"milestone_id": ms["id"], "name": "X"},
    ).json()
    _txn(client, oa, p["id"], type="received", material_id=m["id"], quantity="5")
    bad = _txn(
        client, oa, p["id"], type="consumed", material_id=m["id"], quantity="1", task_id=task["id"]
    )
    assert bad.json()["error"]["code"] == "TASK_PROJECT_MISMATCH"


def test_permissions(client: TestClient, db: Session) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    m = _material(client, oa)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    assert (
        _txn(client, sm, p["id"], type="received", material_id=m["id"], quantity="1").status_code
        == 404
    )  # not a member
    add_members(client, oa, p["id"], sm.user_id, vw.user_id)
    assert (
        _txn(client, sm, p["id"], type="received", material_id=m["id"], quantity="1").status_code
        == 201
    )
    assert client.get(f"{API}/projects/{p['id']}/stock", headers=vw.headers).status_code == 200
    assert (
        _txn(client, vw, p["id"], type="received", material_id=m["id"], quantity="1").status_code
        == 403
    )
    other = signup(client, company="Other")
    assert client.get(f"{API}/projects/{p['id']}/stock", headers=other.headers).status_code == 404
    assert (
        _txn(client, other, p["id"], type="received", material_id=m["id"], quantity="1").status_code
        == 404
    )
