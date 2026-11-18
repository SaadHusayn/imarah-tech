"""Phase 6: dashboards, reports R1–R9 and notifications (RPT-01…09, DSH-01…03, NTF-01)."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.modules.notifications import scans
from app.modules.notifications.models import Notification
from app.modules.orgs.models import Organization
from app.modules.orgs.service import org_today
from tests.helpers import (
    API,
    add_members,
    contractor_actor,
    create_contract,
    create_contractor,
    create_project,
    create_worker,
    make_user,
    signup,
)

DAY1, DAY2 = "2026-11-10", "2026-11-11"  # Tue, Wed


def _seed(client: TestClient, db: Session):  # type: ignore[no-untyped-def]
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    p = create_project(client, oa, budget="200000.00")
    add_members(client, oa, p["id"], sm.user_id, vw.user_id)
    c = create_contractor(client, oa, company_name="Khan Builders")
    contract = create_contract(client, oa, c["id"], p["id"], agreed_amount="100000.00")
    pay = client.post(
        f"{API}/contracts/{contract['id']}/payments",
        headers=oa.headers,
        json={"paid_on": "2026-11-05", "amount": "30000.00", "method": "bank", "reference": "T1"},
    )
    assert pay.status_code == 201, pay.text
    ali = create_worker(client, oa, full_name="Ali")
    bilal = create_worker(client, oa, full_name="Bilal", contractor_id=c["id"])
    for w in (ali, bilal):
        r = client.post(
            f"{API}/workers/{w['id']}/assignments",
            headers=oa.headers,
            json={"project_id": p["id"], "start_date": "2026-11-02"},
        )
        assert r.status_code == 201, r.text
    for day, recs in (
        (
            DAY1,
            [
                {"worker_id": ali["id"], "status": "present", "overtime_hours": "2"},
                {"worker_id": bilal["id"], "status": "half_day"},
            ],
        ),
        (
            DAY2,
            [
                {"worker_id": ali["id"], "status": "absent"},
                {"worker_id": bilal["id"], "status": "present"},
            ],
        ),
    ):
        r = client.put(
            f"{API}/projects/{p['id']}/attendance/{day}", headers=sm.headers, json={"records": recs}
        )
        assert r.status_code == 200, r.text
    m = client.post(
        f"{API}/materials",
        headers=oa.headers,
        json={"name": "Cement", "category": "cement", "unit": "bag", "reorder_level": "50"},
    ).json()
    for body in (
        {"type": "received", "quantity": "100", "unit_price": "10", "txn_date": DAY1},
        {"type": "consumed", "quantity": "70", "txn_date": DAY2},
    ):
        r = client.post(
            f"{API}/projects/{p['id']}/material-transactions",
            headers=oa.headers,
            json={"material_id": m["id"]} | body,
        )
        assert r.status_code == 201, r.text
    ct = contractor_actor(client, oa, c["id"])
    return oa, sm, vw, ct, p, c, ali, bilal, m


def test_attendance_report_totals_csv_and_scope(client: TestClient, db: Session) -> None:
    oa, _sm, vw, ct, p, _c, ali, bilal, _m = _seed(client, db)
    q = {"project_id": p["id"], "from": DAY1, "to": DAY2}
    r = client.get(f"{API}/reports/attendance", headers=oa.headers, params=q).json()
    assert (r["present"], r["half_day"], r["absent"]) == (2, 1, 1)
    assert r["man_days"] == "2.5" and r["overtime_hours"] == "2.0"
    rows = {x["full_name"]: x for x in r["rows"]}
    assert rows["Ali"]["days"] == ["P", "A"] and rows["Bilal"]["days"] == ["H", "P"]
    assert rows["Bilal"]["employer"] == "Khan Builders" and rows["Ali"]["employer"] == "Direct"
    assert r["daily"][0] == {"day": DAY1, "present": 1, "half_day": 1, "absent": 0, "leave": 0}

    csv = client.get(f"{API}/reports/attendance", headers=oa.headers, params=q | {"format": "csv"})
    assert csv.headers["content-type"].startswith("text/csv")
    lines = csv.text.lstrip("﻿").splitlines()
    assert lines[0].startswith("worker,trade,employer,10 Nov,11 Nov,present")
    assert lines[1].startswith("Ali,Mason,Direct,P,A,1,0,1,0,2")

    mine = client.get(f"{API}/reports/attendance", headers=ct.headers, params=q).json()
    assert [x["worker_id"] for x in mine["rows"]] == [bilal["id"]] and mine["present"] == 1
    viewer = client.get(f"{API}/reports/attendance", headers=vw.headers, params=q).json()
    assert viewer["rows"] is None and viewer["daily"][1]["present"] == 1
    assert ali["id"] not in str(viewer)
    too_long = client.get(
        f"{API}/reports/attendance",
        headers=oa.headers,
        params=q | {"from": "2026-01-01"},
    )
    assert too_long.status_code == 422 or too_long.json()["error"]["code"] == "RANGE_TOO_LONG"


def test_ledger_materials_and_cost(client: TestClient, db: Session) -> None:
    oa, sm, vw, ct, p, c, *_rest, m = _seed(client, db)
    led = client.get(f"{API}/reports/contractor-ledger", headers=oa.headers).json()
    assert (led["agreed"], led["paid"], led["balance"]) == ("100000.00", "30000.00", "70000.00")
    assert led["contracts"][0]["payments"][0]["amount"] == "30000.00"
    csv = client.get(
        f"{API}/reports/contractor-ledger", headers=oa.headers, params={"format": "csv"}
    ).text
    assert "payment,2026-11-05,,30000.00,bank,T1" in csv
    assert client.get(f"{API}/reports/contractor-ledger", headers=vw.headers).status_code == 403
    own = client.get(f"{API}/reports/contractor-ledger", headers=ct.headers).json()
    assert (
        len(own["contracts"]) == 1 and own["contracts"][0]["contract"]["contractor_id"] == c["id"]
    )

    q = {"project_id": p["id"], "from": DAY1, "to": DAY2}
    mat = client.get(f"{API}/reports/materials", headers=sm.headers, params=q).json()
    row = mat["rows"][0]
    assert row["period"]["received"] == "100.000" and row["period"]["consumed"] == "70.000"
    assert row["low_stock"] is True and mat["period_received_cost"] == "1000.00"
    only_day2 = client.get(
        f"{API}/reports/materials", headers=sm.headers, params=q | {"from": DAY2}
    ).json()
    assert only_day2["rows"][0]["period"]["received"] == "0"

    ov = client.get(f"{API}/projects/{p['id']}/overview", headers=oa.headers).json()
    assert ov["cost"]["contractors"] == "30000.00" and ov["cost"]["materials"] == "1000.00"
    assert ov["cost"]["total"] == "31000.00" and ov["cost"]["pct_of_budget"] == "15.50"
    assert ov["low_stock"][0]["material_id"] == m["id"]
    assert ov["attendance_today"]["assigned"] == 2
    vov = client.get(f"{API}/projects/{p['id']}/overview", headers=vw.headers).json()
    assert vov["cost"] is None and vov["expiring_insurance"] is None
    cov = client.get(f"{API}/projects/{p['id']}/overview", headers=ct.headers).json()
    assert (
        cov["cost"] is None and cov["low_stock"] == [] and cov["attendance_today"]["assigned"] == 1
    )


def test_dashboards_per_role(client: TestClient, db: Session) -> None:
    oa, sm, vw, ct, p, *_ = _seed(client, db)
    d = client.get(f"{API}/dashboard", headers=oa.headers).json()
    keys = [t["key"] for t in d["tiles"]]
    assert keys == ["projects", "present", "violations", "low_stock", "cost"]
    card = d["projects"][0]
    assert card["id"] == p["id"] and card["low_stock"] == 1 and card["cost"]["total"] == "31000.00"
    assert len(d["attendance_trend"]) == 14 and d["contracts"] is None

    sm_d = client.get(f"{API}/dashboard", headers=sm.headers).json()
    assert [c["id"] for c in sm_d["projects"]] == [p["id"]]
    vw_d = client.get(f"{API}/dashboard", headers=vw.headers).json()
    assert "cost" not in [t["key"] for t in vw_d["tiles"]] and vw_d["projects"][0]["cost"] is None
    ct_d = client.get(f"{API}/dashboard", headers=ct.headers).json()
    assert [t["key"] for t in ct_d["tiles"]] == ["workers", "present", "balance", "violations"]
    assert ct_d["tiles"][2]["value"] == "Rs 70,000" and len(ct_d["contracts"]) == 1

    other = signup(client)
    assert client.get(f"{API}/dashboard", headers=other.headers).json()["projects"] == []
    assert (
        client.get(f"{API}/projects/{p['id']}/overview", headers=other.headers).status_code == 404
    )


def test_progress_safety_insurance_and_summary(client: TestClient, db: Session) -> None:
    oa, sm, vw, ct, p, _c, ali, bilal, _m = _seed(client, db)
    ms = client.post(
        f"{API}/projects/{p['id']}/milestones",
        headers=oa.headers,
        json={"name": "Foundation", "weight_pct": "100"},
    ).json()
    t = client.post(
        f"{API}/projects/{p['id']}/tasks",
        headers=oa.headers,
        json={"milestone_id": ms["id"], "name": "Excavation", "weight": "1"},
    ).json()
    for pct, day in (("20", DAY1), ("50", DAY2)):
        r = client.post(
            f"{API}/tasks/{t['id']}/progress-updates",
            headers=sm.headers,
            json={"new_pct": pct, "effective_date": day},
        )
        assert r.status_code == 201, r.text
    q = {"project_id": p["id"], "from": "2026-11-09", "to": DAY2}
    pr = client.get(f"{API}/reports/progress", headers=vw.headers, params=q).json()
    assert float(pr["progress_pct"]) == 50
    assert [float(u["new_pct"]) for u in pr["updates"]] == [20, 50]
    series = {s["day"]: float(s["progress_pct"]) for s in pr["series"]}
    assert (series["2026-11-09"], series[DAY1], series[DAY2]) == (0, 20, 50)
    assert pr["dprs_submitted"] == 0 and pr["dprs_missing"] == [DAY1, DAY2]
    pdf = client.get(f"{API}/reports/progress", headers=vw.headers, params=q | {"format": "pdf"})
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"

    v = client.post(
        f"{API}/projects/{p['id']}/violations",
        headers=sm.headers,
        json={
            "violation_types": ["no_helmet"],
            "detected_at": "2026-11-11T10:00:00+05:00",
            "worker_id": bilal["id"],
        },
    )
    assert v.status_code == 201
    saf = client.get(f"{API}/reports/safety", headers=oa.headers, params=q | {"format": "csv"}).text
    assert "no_helmet,Bilal,Khan Builders,manual" in saf
    own = client.get(f"{API}/reports/safety", headers=ct.headers, params=q).json()
    assert len(own["violations"]) == 1

    today = org_today(db, oa.org_id)
    pol = client.post(
        f"{API}/insurance-policies",
        headers=oa.headers,
        json={
            "scope": "worker",
            "worker_id": ali["id"],
            "policy_type": "accident",
            "provider": "EFU",
            "policy_number": "A-1",
            "start_date": "2026-01-01",
            "end_date": str(today + timedelta(days=5)),
        },
    )
    assert pol.status_code == 201, pol.text
    ins = client.get(
        f"{API}/reports/insurance", headers=sm.headers, params={"project_id": p["id"]}
    ).json()
    assert [x["policy_number"] for x in ins["policies"]] == ["A-1"]
    assert ins["uninsured"][0]["workers"] == 1  # Bilal
    assert client.get(f"{API}/reports/insurance", headers=vw.headers).status_code == 403
    assert (
        "A-1"
        in client.get(f"{API}/reports/insurance", headers=oa.headers, params={"format": "csv"}).text
    )

    summary = client.get(f"{API}/reports/project-summary/{p['id']}", headers=sm.headers).json()
    assert summary["code"] == p["code"] and summary["overview"]["cost"]["total"] == "31000.00"
    assert summary["contracts"][0]["balance"] == "70000.00"
    assert summary["overview"]["expiring_insurance"][0]["label"].startswith("Ali")
    pdf = client.get(
        f"{API}/reports/project-summary/{p['id']}", headers=oa.headers, params={"format": "pdf"}
    )
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    assert "attachment" in pdf.headers["content-disposition"]
    assert (
        client.get(f"{API}/reports/project-summary/{p['id']}", headers=ct.headers).status_code
        == 403
    )


def test_payroll_report_formats(client: TestClient, db: Session) -> None:
    oa, sm, _vw, _ct, p, *_ = _seed(client, db)
    run = client.post(
        f"{API}/projects/{p['id']}/payroll-runs",
        headers=sm.headers,
        json={"period_date": DAY1},
    )
    assert run.status_code == 201, run.text
    rid = run.json()["id"]
    j = client.get(f"{API}/reports/payroll/{rid}", headers=oa.headers).json()
    assert j["lines"][0]["worker_name"] == "Ali"
    csv = client.get(f"{API}/reports/payroll/{rid}", headers=oa.headers, params={"format": "csv"})
    assert csv.text.lstrip("﻿").startswith("worker,trade")
    pdf = client.get(f"{API}/reports/payroll/{rid}", headers=oa.headers, params={"format": "pdf"})
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def _count(db: Session, **kw: object) -> int:
    stmt = select(func.count()).select_from(Notification)
    for k, v in kw.items():
        stmt = stmt.where(getattr(Notification, k) == v)
    return int(db.scalar(stmt) or 0)


def test_notification_scans_are_idempotent(client: TestClient, db: Session) -> None:
    oa, sm, vw, ct, p, _c, ali, _bilal, _m = _seed(client, db)
    org = db.get(Organization, oa.org_id)
    assert org is not None
    t = client.post(
        f"{API}/projects/{p['id']}/milestones",
        headers=oa.headers,
        json={"name": "M", "weight_pct": "100"},
    ).json()
    client.post(
        f"{API}/projects/{p['id']}/tasks",
        headers=oa.headers,
        json={"milestone_id": t["id"], "name": "Late task", "planned_end": "2026-11-05"},
    )
    client.post(
        f"{API}/insurance-policies",
        headers=oa.headers,
        json={
            "scope": "worker",
            "worker_id": ali["id"],
            "policy_type": "accident",
            "provider": "EFU",
            "policy_number": "A-9",
            "start_date": "2026-01-01",
            "end_date": "2026-11-20",
        },
    )
    now = datetime(2026, 11, 12, 6, 0, tzinfo=UTC)
    first = scans.run_org(db, org, now)
    assert first.low_stock == 2  # OA + SM
    assert first.overdue_task == 2 and first.insurance == 2
    assert first.missing_dpr == 4  # two days × (OA + SM); viewer never notified
    again = scans.run_org(db, org, now)
    assert sum(again.model_dump().values()) == 0
    assert _count(db, user_id=vw.user_id) == 0

    # a new receipt re-arms the low-stock alert once stock is low again
    mid = _m["id"]
    client.post(
        f"{API}/projects/{p['id']}/material-transactions",
        headers=oa.headers,
        json={"material_id": mid, "type": "received", "quantity": "1", "txn_date": DAY2},
    )
    assert scans.run_org(db, org, now).low_stock == 2

    # inbox API
    unread = client.get(f"{API}/notifications/unread-count", headers=sm.headers).json()["unread"]
    assert unread == 6  # low stock ×2 (re-armed), missing DPR ×2, overdue task, insurance
    page = client.get(f"{API}/notifications", headers=sm.headers, params={"unread": True}).json()
    first_id = page["items"][0]["id"]
    assert client.post(f"{API}/notifications/{first_id}/read", headers=sm.headers).json()["read_at"]
    assert (
        client.get(f"{API}/notifications/unread-count", headers=sm.headers).json()["unread"]
        == unread - 1
    )
    assert (
        client.post(f"{API}/notifications/{first_id}/read", headers=oa.headers).status_code == 404
    )
    client.post(f"{API}/notifications/read-all", headers=sm.headers)
    assert client.get(f"{API}/notifications/unread-count", headers=sm.headers).json()["unread"] == 0
    assert client.get(f"{API}/notifications/unread-count", headers=ct.headers).json()["unread"] == 0


def test_violation_notifies_admins_managers_and_contractor(client: TestClient, db: Session) -> None:
    oa, sm, vw, ct, p, _c, _ali, bilal, _m = _seed(client, db)
    v = client.post(
        f"{API}/projects/{p['id']}/violations",
        headers=sm.headers,
        json={
            "violation_types": ["no_helmet", "no_vest"],
            "detected_at": "2026-11-11T10:00:00+05:00",
            "worker_id": bilal["id"],
        },
    ).json()
    for actor in (oa, sm, ct):
        items = client.get(f"{API}/notifications", headers=actor.headers).json()["items"]
        assert items[0]["type"] == "new_violation" and items[0]["entity_id"] == v["id"]
        assert "no helmet, no vest" in items[0]["title"]
    assert _count(db, user_id=vw.user_id) == 0
