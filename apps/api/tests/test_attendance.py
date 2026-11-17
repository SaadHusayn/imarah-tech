from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.audit import AuditLog
from app.common.enums import Role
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

DAY = "2026-11-10"  # a Tuesday in the past


def _setup(client: TestClient, db: Session):  # type: ignore[no-untyped-def]
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    p = create_project(client, oa)
    add_members(client, oa, p["id"], sm.user_id)
    w1 = create_worker(client, oa, full_name="Ali")
    w2 = create_worker(client, oa, full_name="Bilal")
    for w in (w1, w2):
        r = client.post(
            f"{API}/workers/{w['id']}/assignments",
            headers=oa.headers,
            json={"project_id": p["id"], "start_date": "2026-11-02"},
        )
        assert r.status_code == 201
    return oa, sm, p, w1, w2


def test_mark_and_read_sheet(client: TestClient, db: Session) -> None:
    _oa, sm, p, w1, w2 = _setup(client, db)
    url = f"{API}/projects/{p['id']}/attendance/{DAY}"
    empty = client.get(url, headers=sm.headers).json()
    assert empty["summary"]["assigned"] == 2 and empty["summary"]["unmarked"] == 2
    assert empty["default_check_in"] == "08:00" and empty["editable"] is True

    r = client.put(
        url,
        headers=sm.headers,
        json={
            "records": [
                {
                    "worker_id": w1["id"],
                    "status": "present",
                    "check_in": "08:00",
                    "check_out": "19:00",
                    "overtime_hours": "2",
                },
                {
                    "worker_id": w2["id"],
                    "status": "absent",
                    "check_in": "08:00",
                    "overtime_hours": "3",
                },
            ]
        },
    )
    assert r.status_code == 200, r.text
    sheet = r.json()
    rows = {row["full_name"]: row["record"] for row in sheet["rows"]}
    assert rows["Ali"]["check_out"] == "19:00" and rows["Ali"]["overtime_hours"] == "2.0"
    assert rows["Ali"]["source"] == "manual"
    # absent clears times and overtime
    assert rows["Bilal"]["check_in"] is None and rows["Bilal"]["overtime_hours"] == "0.0"
    assert sheet["summary"] == {
        "assigned": 2,
        "present": 1,
        "half_day": 0,
        "absent": 1,
        "leave": 0,
        "unmarked": 0,
        "overtime_hours": "2.0",
    }


def test_edit_is_audited(client: TestClient, db: Session) -> None:
    _oa, sm, p, w1, _ = _setup(client, db)
    url = f"{API}/projects/{p['id']}/attendance/{DAY}"
    client.put(
        url, headers=sm.headers, json={"records": [{"worker_id": w1["id"], "status": "present"}]}
    )
    before = db.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(AuditLog.entity_type == "attendance_record")
    )
    client.put(
        url, headers=sm.headers, json={"records": [{"worker_id": w1["id"], "status": "half_day"}]}
    )
    # unchanged save is not audited
    client.put(
        url, headers=sm.headers, json={"records": [{"worker_id": w1["id"], "status": "half_day"}]}
    )
    after = db.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(AuditLog.entity_type == "attendance_record")
    )
    assert (after or 0) - (before or 0) == 1


def test_date_rules(client: TestClient, db: Session) -> None:
    oa, sm, p, w1, _ = _setup(client, db)
    tomorrow = org_today(db, oa.org_id) + timedelta(days=1)
    body = {"records": [{"worker_id": w1["id"], "status": "present"}]}
    future = client.put(
        f"{API}/projects/{p['id']}/attendance/{tomorrow}", headers=sm.headers, json=body
    )
    assert future.json()["error"]["code"] == "FUTURE_DATE"
    early = client.put(
        f"{API}/projects/{p['id']}/attendance/2025-12-31", headers=sm.headers, json=body
    )
    assert early.json()["error"]["code"] == "BEFORE_PROJECT_START"
    # assigned from 2026-11-02 only
    not_yet = client.put(
        f"{API}/projects/{p['id']}/attendance/2026-10-30", headers=sm.headers, json=body
    )
    assert not_yet.json()["error"]["code"] == "NOT_ASSIGNED_ON_DATE"


def test_times_validated(client: TestClient, db: Session) -> None:
    _, sm, p, w1, _ = _setup(client, db)
    url = f"{API}/projects/{p['id']}/attendance/{DAY}"
    bad = client.put(
        url,
        headers=sm.headers,
        json={
            "records": [
                {
                    "worker_id": w1["id"],
                    "status": "present",
                    "check_in": "18:00",
                    "check_out": "08:00",
                }
            ]
        },
    )
    assert bad.status_code == 422
    bad2 = client.put(
        url,
        headers=sm.headers,
        json={"records": [{"worker_id": w1["id"], "status": "present", "check_in": "25:00"}]},
    )
    assert bad2.status_code == 422


def test_sheet_only_lists_workers_assigned_that_day(client: TestClient, db: Session) -> None:
    oa, sm, p, _, _ = _setup(client, db)
    late = create_worker(client, oa)
    client.post(
        f"{API}/workers/{late['id']}/assignments",
        headers=oa.headers,
        json={"project_id": p["id"], "start_date": "2026-11-12"},
    )
    assert (
        client.get(f"{API}/projects/{p['id']}/attendance/2026-11-10", headers=sm.headers).json()[
            "summary"
        ]["assigned"]
        == 2
    )
    assert (
        client.get(f"{API}/projects/{p['id']}/attendance/2026-11-12", headers=sm.headers).json()[
            "summary"
        ]["assigned"]
        == 3
    )


def test_contractor_reads_own_crew_but_cannot_mark(client: TestClient, db: Session) -> None:
    oa, _sm, p, _, _ = _setup(client, db)
    c = create_contractor(client, oa)
    create_contract(client, oa, c["id"], p["id"])
    ct = contractor_actor(client, oa, c["id"])
    mine = create_worker(client, ct)
    client.post(
        f"{API}/workers/{mine['id']}/assignments",
        headers=ct.headers,
        json={"project_id": p["id"], "start_date": "2026-11-02"},
    )
    sheet = client.get(f"{API}/projects/{p['id']}/attendance/{DAY}", headers=ct.headers).json()
    assert [r["worker_id"] for r in sheet["rows"]] == [mine["id"]]
    assert sheet["editable"] is False
    r = client.put(
        f"{API}/projects/{p['id']}/attendance/{DAY}",
        headers=ct.headers,
        json={"records": [{"worker_id": mine["id"], "status": "present"}]},
    )
    assert r.status_code == 403  # anti-padding: contractors never mark attendance (D-013)


def test_viewer_sees_summary_only(client: TestClient, db: Session) -> None:
    oa, sm, p, w1, _ = _setup(client, db)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    add_members(client, oa, p["id"], sm.user_id, vw.user_id)
    client.put(
        f"{API}/projects/{p['id']}/attendance/{DAY}",
        headers=sm.headers,
        json={"records": [{"worker_id": w1["id"], "status": "present"}]},
    )
    sheet = client.get(f"{API}/projects/{p['id']}/attendance/{DAY}", headers=vw.headers).json()
    assert sheet["rows"] == [] and sheet["summary"]["present"] == 1
    assert (
        client.get(
            f"{API}/projects/{p['id']}/attendance",
            headers=vw.headers,
            params={"from": DAY, "to": DAY},
        ).status_code
        == 403
    )


def test_range_query(client: TestClient, db: Session) -> None:
    _, sm, p, w1, w2 = _setup(client, db)
    for d in ("2026-11-09", "2026-11-10"):
        client.put(
            f"{API}/projects/{p['id']}/attendance/{d}",
            headers=sm.headers,
            json={"records": [{"worker_id": w1["id"], "status": "present"}]},
        )
    rows = client.get(
        f"{API}/projects/{p['id']}/attendance",
        headers=sm.headers,
        params={"from": "2026-11-01", "to": "2026-11-30"},
    ).json()
    assert [r["work_date"] for r in rows] == ["2026-11-09", "2026-11-10"]
    one = client.get(
        f"{API}/projects/{p['id']}/attendance",
        headers=sm.headers,
        params={"from": "2026-11-01", "to": "2026-11-30", "worker_id": w2["id"]},
    ).json()
    assert one == []
    too_long = client.get(
        f"{API}/projects/{p['id']}/attendance",
        headers=sm.headers,
        params={"from": "2026-01-01", "to": "2026-11-30"},
    )
    assert too_long.json()["error"]["code"] == "RANGE_TOO_LONG"
