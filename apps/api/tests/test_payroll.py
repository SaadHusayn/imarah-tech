"""Payroll lifecycle through the API (PAY-01…06, BR-PAY, BR-ATT-7)."""

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.modules.orgs.service import org_today
from app.modules.payroll.models import WorkerAdvance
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

WEEK = [
    "2026-11-09",
    "2026-11-10",
    "2026-11-11",
    "2026-11-12",
    "2026-11-13",
    "2026-11-14",
]  # Mon–Sat


def _mark(
    client: TestClient, actor, project_id: str, worker_id: str, day: str, status: str, ot: str = "0"
):  # type: ignore[no-untyped-def]
    r = client.put(
        f"{API}/projects/{project_id}/attendance/{day}",
        headers=actor.headers,
        json={"records": [{"worker_id": worker_id, "status": status, "overtime_hours": ot}]},
    )
    assert r.status_code == 200, r.text


def _setup(client: TestClient, db: Session):  # type: ignore[no-untyped-def]
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    p = create_project(client, oa)
    add_members(client, oa, p["id"], sm.user_id)
    w = create_worker(client, oa, full_name="Ali Direct", rate="2400")
    client.post(
        f"{API}/workers/{w['id']}/assignments",
        headers=oa.headers,
        json={"project_id": p["id"], "start_date": "2026-11-02"},
    )
    statuses = ["present", "present", "half_day", "absent", "leave", "present"]
    for d, s in zip(WEEK, statuses, strict=True):
        _mark(client, sm, p["id"], w["id"], d, s, ot="2" if d == "2026-11-09" else "0")
    return oa, sm, p, w


def _run(client: TestClient, actor, project_id: str, day: str = "2026-11-11"):  # type: ignore[no-untyped-def]
    r = client.post(
        f"{API}/projects/{project_id}/payroll-runs",
        headers=actor.headers,
        json={"period_date": day},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_generate_direct_run_from_attendance(client: TestClient, db: Session) -> None:
    oa, sm, p, w = _setup(client, db)
    # contractor worker must not appear in a direct run
    c = create_contractor(client, oa)
    create_contract(client, oa, c["id"], p["id"])
    cw = create_worker(client, oa, contractor_id=c["id"])
    client.post(
        f"{API}/workers/{cw['id']}/assignments",
        headers=oa.headers,
        json={"project_id": p["id"], "start_date": "2026-11-02"},
    )

    run = _run(client, sm, p["id"])
    assert (run["period_start"], run["period_end"]) == (
        "2026-11-09",
        "2026-11-15",
    )  # weekly, Monday start
    assert run["scope"] == "direct" and run["status"] == "draft" and run["can_edit"] is True
    [line] = run["lines"]
    assert line["worker_id"] == w["id"]
    assert line["days_present"] == "3.0" and line["days_half"] == "1.0"
    assert (
        line["days_absent"] == "1.0"
        and line["days_leave"] == "1.0"
        and line["days_unmarked"] == "0.0"  # Sunday is a day off, not a missing day
    )
    assert line["base_amount"] == "8400.00"  # 3.5 × 2400; leave unpaid for daily wage
    assert line["overtime_amount"] == "900.00"  # 2h × 300 × 1.5
    assert line["net_amount"] == "9300.00"
    assert len(line["breakdown"]["days"]) == 7
    assert run["totals"]["net"] == "9300.00"
    assert float(run["totals"]["unmarked_days"]) == 0


def test_overlapping_run_rejected(client: TestClient, db: Session) -> None:
    _, sm, p, _ = _setup(client, db)
    _run(client, sm, p["id"])
    r = client.post(
        f"{API}/projects/{p['id']}/payroll-runs",
        headers=sm.headers,
        json={"period_date": "2026-11-14"},
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "PAYROLL_OVERLAP"


def test_adjustments_and_negative_guard(client: TestClient, db: Session) -> None:
    _, sm, p, _ = _setup(client, db)
    line = _run(client, sm, p["id"])["lines"][0]
    url = f"{API}/payroll-lines/{line['id']}/items"
    r = client.post(
        url, headers=sm.headers, json={"type": "bonus", "amount": "1000", "note": "Eid"}
    )
    assert r.json()["lines"][0]["net_amount"] == "10300.00"
    r = client.post(url, headers=sm.headers, json={"type": "deduction", "amount": "300"})
    assert r.json()["lines"][0]["net_amount"] == "10000.00"
    too_much = client.post(url, headers=sm.headers, json={"type": "deduction", "amount": "50000"})
    assert too_much.json()["error"]["code"] == "PAYROLL_NET_NEGATIVE"
    item_id = next(i["id"] for i in r.json()["lines"][0]["items"] if i["type"] == "deduction")
    r = client.delete(f"{API}/payroll-line-items/{item_id}", headers=sm.headers)
    assert r.json()["lines"][0]["net_amount"] == "10300.00"


def test_full_lifecycle_with_advance_lock_and_payslip(client: TestClient, db: Session) -> None:
    _oa, sm, p, w = _setup(client, db)
    adv = client.post(
        f"{API}/workers/{w['id']}/advances",
        headers=sm.headers,
        json={"project_id": p["id"], "given_on": "2026-11-05", "amount": "3000", "note": "peshgi"},
    )
    assert adv.status_code == 201

    run = _run(client, sm, p["id"])
    line = run["lines"][0]
    assert line["advance_recovery_amount"] == "3000.00" and line["net_amount"] == "6300.00"
    assert any(i["auto"] and i["type"] == "advance_recovery" for i in line["items"])

    # bonus survives regeneration; auto recovery is recomputed
    client.post(
        f"{API}/payroll-lines/{line['id']}/items",
        headers=sm.headers,
        json={"type": "bonus", "amount": "500"},
    )
    regen = client.post(f"{API}/payroll-runs/{run['id']}/regenerate", headers=sm.headers).json()
    assert regen["lines"][0]["net_amount"] == "6800.00"
    line_id = regen["lines"][0]["id"]

    # must go through review
    assert (
        client.post(f"{API}/payroll-runs/{run['id']}/finalize", headers=sm.headers).json()["error"][
            "code"
        ]
        == "INVALID_STATUS"
    )
    assert (
        client.post(f"{API}/payroll-runs/{run['id']}/submit-review", headers=sm.headers).json()[
            "status"
        ]
        == "review"
    )

    # attendance edited after generation → stale
    _mark(client, sm, p["id"], w["id"], "2026-11-15", "present")
    stale = client.post(f"{API}/payroll-runs/{run['id']}/finalize", headers=sm.headers)
    assert stale.json()["error"]["code"] == "PAYROLL_STALE"
    regen = client.post(f"{API}/payroll-runs/{run['id']}/regenerate", headers=sm.headers).json()
    assert regen["lines"][0]["net_amount"] == "9200.00"  # +2400 for the Sunday
    line_id = regen["lines"][0]["id"]

    fin = client.post(f"{API}/payroll-runs/{run['id']}/finalize", headers=sm.headers)
    assert fin.status_code == 200, fin.text
    assert fin.json()["status"] == "finalized"

    # advance booked as recovered
    advance = db.get(WorkerAdvance, __import__("uuid").UUID(adv.json()["id"]))
    db.refresh(advance)
    assert advance is not None and advance.recovered_amount == Decimal("3000.00")

    # attendance for the period is locked
    locked = client.put(
        f"{API}/projects/{p['id']}/attendance/2026-11-10",
        headers=sm.headers,
        json={"records": [{"worker_id": w["id"], "status": "absent"}]},
    )
    assert locked.status_code == 409 and locked.json()["error"]["code"] == "ATTENDANCE_LOCKED"
    sheet = client.get(f"{API}/projects/{p['id']}/attendance/2026-11-10", headers=sm.headers).json()
    assert sheet["rows"][0]["locked"] is True

    # finalized runs are immutable
    assert (
        client.post(f"{API}/payroll-runs/{run['id']}/regenerate", headers=sm.headers).json()[
            "error"
        ]["code"]
        == "RUN_NOT_EDITABLE"
    )
    assert client.delete(f"{API}/payroll-runs/{run['id']}", headers=sm.headers).status_code == 409

    # payment → run paid
    paid = client.post(
        f"{API}/payroll-lines/{line_id}/mark-paid",
        headers=sm.headers,
        json={"paid_on": "2026-11-16", "method": "jazzcash", "reference": "JC-123"},
    )
    assert paid.json()["status"] == "paid"
    again = client.post(
        f"{API}/payroll-lines/{line_id}/mark-paid",
        headers=sm.headers,
        json={"paid_on": "2026-11-16", "method": "cash"},
    )
    assert again.json()["error"]["code"] == "ALREADY_PAID"

    pdf = client.get(f"{API}/payroll-lines/{line_id}/payslip.pdf", headers=sm.headers)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    csv = client.get(f"{API}/payroll-runs/{run['id']}/export.csv", headers=sm.headers)
    assert csv.status_code == 200 and "Ali Direct" in csv.text and "9200.00" in csv.text


def test_cannot_finalize_open_period(client: TestClient, db: Session) -> None:
    oa, sm, p, _w = _setup(client, db)
    today = org_today(db, oa.org_id)
    run = _run(client, sm, p["id"], str(today))
    client.post(f"{API}/payroll-runs/{run['id']}/submit-review", headers=sm.headers)
    r = client.post(f"{API}/payroll-runs/{run['id']}/finalize", headers=sm.headers)
    assert r.json()["error"]["code"] == "PERIOD_NOT_ENDED"
    assert client.delete(f"{API}/payroll-runs/{run['id']}", headers=sm.headers).status_code == 204


def test_contractor_runs_own_crew_only(client: TestClient, db: Session) -> None:
    oa, sm, p, _ = _setup(client, db)
    c = create_contractor(client, oa)
    create_contract(client, oa, c["id"], p["id"])
    ct = contractor_actor(client, oa, c["id"])
    mine = create_worker(client, ct, rate="2000")
    client.post(
        f"{API}/workers/{mine['id']}/assignments",
        headers=ct.headers,
        json={"project_id": p["id"], "start_date": "2026-11-02"},
    )
    _mark(client, sm, p["id"], mine["id"], "2026-11-10", "present")

    run = _run(client, ct, p["id"])
    assert run["scope"] == "contractor" and run["contractor_id"] == c["id"]
    assert [x["worker_id"] for x in run["lines"]] == [mine["id"]]
    assert run["lines"][0]["base_amount"] == "2000.00"

    # SM/OA can view but not change a contractor's run (P3)
    view = client.get(f"{API}/payroll-runs/{run['id']}", headers=sm.headers).json()
    assert view["can_edit"] is False
    assert (
        client.post(f"{API}/payroll-runs/{run['id']}/regenerate", headers=oa.headers).status_code
        == 403
    )
    # contractor sees only own runs; the SM's direct run is invisible
    direct = _run(client, sm, p["id"])
    assert [
        r["id"]
        for r in client.get(f"{API}/projects/{p['id']}/payroll-runs", headers=ct.headers).json()
    ] == [run["id"]]
    assert client.get(f"{API}/payroll-runs/{direct['id']}", headers=ct.headers).status_code == 404
    # advances for a contractor's worker are the contractor's to record
    r = client.post(
        f"{API}/workers/{mine['id']}/advances",
        headers=sm.headers,
        json={"project_id": p["id"], "given_on": "2026-11-05", "amount": "100"},
    )
    assert r.status_code == 403


def test_viewer_and_outsiders(client: TestClient, db: Session) -> None:
    oa, sm, p, _w = _setup(client, db)
    run = _run(client, sm, p["id"])
    vw = make_user(db, oa.org_id, Role.VIEWER)
    add_members(client, oa, p["id"], sm.user_id, vw.user_id)
    assert (
        client.get(f"{API}/projects/{p['id']}/payroll-runs", headers=vw.headers).status_code == 403
    )
    assert client.get(f"{API}/payroll-runs/{run['id']}", headers=vw.headers).status_code == 403
    other_sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    assert (
        client.get(f"{API}/payroll-runs/{run['id']}", headers=other_sm.headers).status_code == 404
    )
    other_org = signup(client, company="Other")
    assert (
        client.get(f"{API}/payroll-runs/{run['id']}", headers=other_org.headers).status_code == 404
    )


def test_worker_moving_projects_mid_week_paid_per_project(client: TestClient, db: Session) -> None:
    oa = signup(client)
    p1 = create_project(client, oa)
    p2 = create_project(client, oa)
    w = create_worker(client, oa, rate="1000")
    a = client.post(
        f"{API}/workers/{w['id']}/assignments",
        headers=oa.headers,
        json={"project_id": p1["id"], "start_date": "2026-11-09"},
    ).json()
    client.patch(
        f"{API}/assignments/{a['id']}", headers=oa.headers, json={"end_date": "2026-11-11"}
    )
    client.post(
        f"{API}/workers/{w['id']}/assignments",
        headers=oa.headers,
        json={"project_id": p2["id"], "start_date": "2026-11-12"},
    )
    for d in ("2026-11-09", "2026-11-10", "2026-11-11"):
        _mark(client, oa, p1["id"], w["id"], d, "present")
    for d in ("2026-11-12", "2026-11-13"):
        _mark(client, oa, p2["id"], w["id"], d, "present")
    r1 = _run(client, oa, p1["id"])
    r2 = _run(client, oa, p2["id"])  # same worker, same week, other project: allowed
    assert (
        r1["lines"][0]["base_amount"] == "3000.00" and len(r1["lines"][0]["breakdown"]["days"]) == 3
    )
    assert (
        r2["lines"][0]["base_amount"] == "2000.00" and len(r2["lines"][0]["breakdown"]["days"]) == 4
    )


def test_unmarked_days_salaried_paid_daily_unpaid(client: TestClient, db: Session) -> None:
    """D-047: exception-based pay for salaried staff; daily wage only for marked days."""
    oa = signup(client)
    p = create_project(client, oa)
    salaried = create_worker(client, oa, full_name="Sana", wage_type="monthly", rate="78000")
    daily = create_worker(client, oa, full_name="Ali", rate="2400")
    for w in (salaried, daily):
        client.post(
            f"{API}/workers/{w['id']}/assignments",
            headers=oa.headers,
            json={"project_id": p["id"], "start_date": "2026-11-02"},
        )
    # nothing marked for the week of 9 Nov (Mon–Sat working, Nov 2026 = 25 working days)
    run = _run(client, oa, p["id"])
    lines = {x["worker_name"]: x for x in run["lines"]}
    assert lines["Sana"]["base_amount"] == "18720.00"  # 6 × 78000/25
    assert lines["Ali"]["base_amount"] == "0.00"
    assert float(run["totals"]["unmarked_days"]) == 6  # only Ali's unpaid days need attention
