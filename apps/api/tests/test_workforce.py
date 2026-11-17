import io
import uuid
from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.modules.workforce.service import rate_on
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


def test_create_direct_worker_with_initial_wage(client: TestClient) -> None:
    oa = signup(client)
    w = create_worker(client, oa, cnic="4210199999991", rate="3000")
    assert w["cnic"] == "42101-9999999-1"
    assert w["contractor_id"] is None
    assert w["current_wage"] == {
        "wage_type": "daily",
        "rate": "3000.00",
        "effective_from": "2026-01-01",
    }
    assert w["current_assignment"] is None


def test_cnic_rules(client: TestClient) -> None:
    oa = signup(client)
    create_worker(client, oa, cnic="42101-0000001-1")
    dup = client.post(
        f"{API}/workers",
        headers=oa.headers,
        json={
            "full_name": "Dup",
            "cnic": "4210100000011",
            "trade": "helper",
            "skill_level": "unskilled",
            "join_date": "2026-01-01",
            "wage_type": "daily",
            "rate": "1500",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CNIC_TAKEN"
    bad = client.post(
        f"{API}/workers",
        headers=oa.headers,
        json={
            "full_name": "Bad",
            "cnic": "12-34",
            "trade": "helper",
            "skill_level": "unskilled",
            "join_date": "2026-01-01",
            "wage_type": "daily",
            "rate": "1500",
        },
    )
    assert bad.status_code == 422


def test_wage_history_and_rate_resolution(client: TestClient, db: Session) -> None:
    oa = signup(client)
    w = create_worker(client, oa, rate="2000")
    url = f"{API}/workers/{w['id']}/wage-rates"
    r = client.post(
        url,
        headers=oa.headers,
        json={"wage_type": "daily", "rate": "2400", "effective_from": "2026-06-15"},
    )
    assert r.status_code == 201
    dup = client.post(
        url,
        headers=oa.headers,
        json={"wage_type": "daily", "rate": "1", "effective_from": "2026-06-15"},
    )
    assert dup.json()["error"]["code"] == "WAGE_RATE_EXISTS"
    wid = uuid.UUID(w["id"])
    assert rate_on(db, wid, date(2025, 12, 31)) is None
    assert rate_on(db, wid, date(2026, 6, 14)).rate == Decimal("2000.00")  # type: ignore[union-attr]
    assert rate_on(db, wid, date(2026, 6, 15)).rate == Decimal("2400.00")  # type: ignore[union-attr]
    history = client.get(url, headers=oa.headers).json()
    assert [h["effective_from"] for h in history] == ["2026-06-15", "2026-01-01"]


def test_assignment_overlap_prevented(client: TestClient) -> None:
    oa = signup(client)
    p1 = create_project(client, oa)
    p2 = create_project(client, oa)
    w = create_worker(client, oa)
    url = f"{API}/workers/{w['id']}/assignments"
    a = client.post(
        url, headers=oa.headers, json={"project_id": p1["id"], "start_date": "2026-02-01"}
    )
    assert a.status_code == 201
    clash = client.post(
        url, headers=oa.headers, json={"project_id": p2["id"], "start_date": "2026-03-01"}
    )
    assert clash.status_code == 409
    assert clash.json()["error"]["code"] == "ASSIGNMENT_OVERLAP"

    end = client.patch(
        f"{API}/assignments/{a.json()['id']}", headers=oa.headers, json={"end_date": "2026-02-28"}
    )
    assert end.status_code == 200
    ok = client.post(
        url, headers=oa.headers, json={"project_id": p2["id"], "start_date": "2026-03-01"}
    )
    assert ok.status_code == 201
    history = client.get(url, headers=oa.headers).json()
    assert [h["project_id"] for h in history] == [p2["id"], p1["id"]]


def test_assignment_cannot_precede_project_start(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa, start_date="2026-05-01")
    w = create_worker(client, oa)
    r = client.post(
        f"{API}/workers/{w['id']}/assignments",
        headers=oa.headers,
        json={"project_id": p["id"], "start_date": "2026-04-01"},
    )
    assert r.json()["error"]["code"] == "INVALID_DATES"


def test_site_manager_assigns_only_to_own_projects(client: TestClient, db: Session) -> None:
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    mine = create_project(client, oa)
    other = create_project(client, oa)
    add_members(client, oa, mine["id"], sm.user_id)
    w = create_worker(client, sm)  # SM can add direct hires
    url = f"{API}/workers/{w['id']}/assignments"
    assert (
        client.post(
            url, headers=sm.headers, json={"project_id": other["id"], "start_date": "2026-02-01"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            url, headers=sm.headers, json={"project_id": mine["id"], "start_date": "2026-02-01"}
        ).status_code
        == 201
    )


def test_contractor_manages_only_own_workers(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    mine = create_contractor(client, oa)
    theirs = create_contractor(client, oa)
    ct = contractor_actor(client, oa, mine["id"])

    # contractor_id in body is ignored: forced to the contractor's own record
    w = create_worker(client, ct, contractor_id=theirs["id"])
    assert w["contractor_id"] == mine["id"]
    other = create_worker(client, oa, contractor_id=theirs["id"])
    direct = create_worker(client, oa)

    listing = client.get(f"{API}/workers", headers=ct.headers).json()
    assert [x["id"] for x in listing["items"]] == [w["id"]]
    assert client.get(f"{API}/workers/{other['id']}", headers=ct.headers).status_code == 404
    assert client.get(f"{API}/workers/{direct['id']}", headers=ct.headers).status_code == 404
    move = client.patch(
        f"{API}/workers/{w['id']}", headers=ct.headers, json={"contractor_id": None}
    )
    assert move.status_code == 403

    # BR-CT-1: needs an *active* contract on the project to assign
    url = f"{API}/workers/{w['id']}/assignments"
    contract = create_contract(client, oa, mine["id"], p["id"], status="draft")
    no = client.post(
        url, headers=ct.headers, json={"project_id": p["id"], "start_date": "2026-02-01"}
    )
    assert no.json()["error"]["code"] == "CONTRACT_REQUIRED"
    client.patch(f"{API}/contracts/{contract['id']}", headers=oa.headers, json={"status": "active"})
    yes = client.post(
        url, headers=ct.headers, json={"project_id": p["id"], "start_date": "2026-02-01"}
    )
    assert yes.status_code == 201


def test_viewer_sees_limited_fields_on_own_projects(client: TestClient, db: Session) -> None:
    oa = signup(client)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    p = create_project(client, oa)
    add_members(client, oa, p["id"], vw.user_id)
    on = create_worker(client, oa)
    off = create_worker(client, oa)
    client.post(
        f"{API}/workers/{on['id']}/assignments",
        headers=oa.headers,
        json={"project_id": p["id"], "start_date": "2026-01-01"},
    )

    items = client.get(f"{API}/workers", headers=vw.headers).json()["items"]
    assert [x["id"] for x in items] == [on["id"]]
    assert "cnic" not in items[0] and "phone" not in items[0] and "current_wage" not in items[0]
    assert client.get(f"{API}/workers/{off['id']}", headers=vw.headers).status_code == 404
    assert client.get(f"{API}/workers/{on['id']}/wage-rates", headers=vw.headers).status_code == 403
    assert client.post(
        f"{API}/workers", headers=vw.headers, json={"full_name": "x"}
    ).status_code in (403, 422)


def test_project_filter_and_archive_closes_assignment(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    w = create_worker(client, oa)
    create_worker(client, oa)
    client.post(
        f"{API}/workers/{w['id']}/assignments",
        headers=oa.headers,
        json={"project_id": p["id"], "start_date": "2026-01-01"},
    )
    on_project = client.get(
        f"{API}/workers", headers=oa.headers, params={"project_id": p["id"]}
    ).json()
    assert [x["id"] for x in on_project["items"]] == [w["id"]]
    assert on_project["items"][0]["current_assignment"]["project_id"] == p["id"]

    assert client.delete(f"{API}/workers/{w['id']}", headers=oa.headers).status_code == 204
    assert (
        client.get(f"{API}/workers", headers=oa.headers, params={"project_id": p["id"]}).json()[
            "total"
        ]
        == 0
    )


def test_worker_photo_and_consent(client: TestClient) -> None:
    oa = signup(client)
    w = create_worker(client, oa)
    buf = io.BytesIO()
    Image.new("RGB", (800, 1000), (90, 60, 40)).save(buf, format="JPEG")
    r = client.post(
        f"{API}/workers/{w['id']}/photo",
        headers=oa.headers,
        files={"file": ("f.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert r.status_code == 200
    assert r.json()["photo_url"].startswith("memory://")
    consent = client.patch(
        f"{API}/workers/{w['id']}", headers=oa.headers, json={"biometric_consent": True}
    )
    assert consent.json()["biometric_consent"] is True
