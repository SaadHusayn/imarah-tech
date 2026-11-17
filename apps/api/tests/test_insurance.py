from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.common.enums import PolicyStatus, Role
from app.modules.insurance.service import status_of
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


def test_status_boundaries() -> None:
    t = date(2026, 11, 18)
    assert status_of(t + timedelta(days=1), t + timedelta(days=400), t, 30) == PolicyStatus.UPCOMING
    assert status_of(t, t + timedelta(days=31), t, 30) == PolicyStatus.ACTIVE
    assert status_of(t, t + timedelta(days=30), t, 30) == PolicyStatus.EXPIRING_SOON
    assert status_of(t - timedelta(days=10), t, t, 30) == PolicyStatus.EXPIRING_SOON  # last day
    assert status_of(t - timedelta(days=10), t - timedelta(days=1), t, 30) == PolicyStatus.EXPIRED


def _policy(client: TestClient, actor, **kw):  # type: ignore[no-untyped-def]
    body = {
        "policy_type": "accident",
        "provider": "EFU",
        "policy_number": "P-1",
        "start_date": "2026-01-01",
        "end_date": "2027-12-31",
    } | kw
    return client.post(f"{API}/insurance-policies", headers=actor.headers, json=body)


def test_worker_and_project_policies(client: TestClient, db: Session) -> None:
    oa = signup(client)
    today = org_today(db, oa.org_id)
    p = create_project(client, oa)
    w = create_worker(client, oa)
    wp = _policy(
        client, oa, scope="worker", worker_id=w["id"], end_date=str(today + timedelta(days=10))
    )
    assert wp.status_code == 201, wp.text
    assert wp.json()["status"] == "expiring_soon" and wp.json()["worker_name"] == w["full_name"]
    pp = _policy(
        client, oa, scope="project", project_id=p["id"], policy_type="car", policy_number="CAR-7"
    )
    assert pp.json()["status"] == "active" and pp.json()["project_code"] == p["code"]
    bad = _policy(client, oa, scope="worker", project_id=p["id"])
    assert bad.status_code == 422
    soon = client.get(
        f"{API}/insurance-policies", headers=oa.headers, params={"status": "expiring_soon"}
    ).json()
    assert [x["id"] for x in soon["items"]] == [wp.json()["id"]]
    upd = client.patch(
        f"{API}/insurance-policies/{wp.json()['id']}",
        headers=oa.headers,
        json={"end_date": "2028-01-01"},
    )
    assert upd.json()["status"] == "active"


def test_group_coverage_and_uninsured(client: TestClient, db: Session) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    a = create_worker(client, oa, full_name="A")
    b = create_worker(client, oa, full_name="B")
    c = create_worker(client, oa, full_name="C")
    for w in (a, b, c):
        client.post(
            f"{API}/workers/{w['id']}/assignments",
            headers=oa.headers,
            json={"project_id": p["id"], "start_date": "2026-01-01"},
        )
    url = f"{API}/projects/{p['id']}/uninsured-workers"
    assert {x["full_name"] for x in client.get(url, headers=oa.headers).json()} == {"A", "B", "C"}

    _policy(client, oa, scope="worker", worker_id=a["id"])
    _policy(
        client,
        oa,
        scope="worker",
        worker_id=c["id"],
        start_date="2025-01-01",
        end_date="2025-12-31",
    )  # expired
    group = _policy(
        client, oa, scope="project", project_id=p["id"], policy_type="group_life"
    ).json()
    r = client.put(
        f"{API}/insurance-policies/{group['id']}/workers",
        headers=oa.headers,
        json={"worker_ids": [b["id"]]},
    )
    assert [x["full_name"] for x in r.json()] == ["B"]
    assert [x["full_name"] for x in client.get(url, headers=oa.headers).json()] == ["C"]
    covering_b = client.get(
        f"{API}/insurance-policies", headers=oa.headers, params={"worker_id": b["id"]}
    ).json()
    assert [x["id"] for x in covering_b["items"]] == [group["id"]]
    assert (
        client.get(f"{API}/insurance-policies/{group['id']}", headers=oa.headers).json()[
            "covered_worker_count"
        ]
        == 1
    )


def test_contractor_rules(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    mine = create_contractor(client, oa)
    create_contract(client, oa, mine["id"], p["id"])
    ct = contractor_actor(client, oa, mine["id"])
    own = create_worker(client, ct)
    other = create_worker(client, oa)
    assert _policy(client, ct, scope="worker", worker_id=own["id"]).status_code == 201
    assert _policy(client, ct, scope="worker", worker_id=other["id"]).status_code == 404
    assert _policy(client, ct, scope="project", project_id=p["id"]).status_code == 403
    _policy(client, oa, scope="worker", worker_id=other["id"])
    _policy(client, oa, scope="project", project_id=p["id"])
    seen = client.get(f"{API}/insurance-policies", headers=ct.headers).json()["items"]
    assert {(x["scope"], x["worker_id"]) for x in seen} == {
        ("worker", own["id"]),
        ("project", None),
    }
    proj = next(x for x in seen if x["scope"] == "project")
    assert proj["can_edit"] is False


def test_viewer_and_site_manager_scope(client: TestClient, db: Session) -> None:
    oa = signup(client)
    mine = create_project(client, oa)
    other = create_project(client, oa)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    add_members(client, oa, mine["id"], sm.user_id, vw.user_id)
    w = create_worker(client, oa)
    _policy(client, oa, scope="worker", worker_id=w["id"])
    _policy(client, oa, scope="project", project_id=mine["id"])
    _policy(client, oa, scope="project", project_id=other["id"])

    vw_items = client.get(f"{API}/insurance-policies", headers=vw.headers).json()["items"]
    assert [(x["scope"], x["project_id"]) for x in vw_items] == [("project", mine["id"])]
    assert _policy(client, vw, scope="project", project_id=mine["id"]).status_code == 403
    assert (
        client.get(f"{API}/projects/{mine['id']}/uninsured-workers", headers=vw.headers).status_code
        == 403
    )

    assert _policy(client, sm, scope="project", project_id=other["id"]).status_code == 404
    assert _policy(client, sm, scope="project", project_id=mine["id"]).status_code == 201
    assert _policy(client, sm, scope="worker", worker_id=w["id"]).status_code == 201
    assert (
        len(client.get(f"{API}/insurance-policies", headers=sm.headers).json()["items"]) == 4
    )  # 2 worker + 2 on mine


def test_document_upload_and_archive(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    pol = _policy(client, oa, scope="project", project_id=p["id"]).json()
    pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
    r = client.post(
        f"{API}/insurance-policies/{pol['id']}/document",
        headers=oa.headers,
        files={"file": ("policy.pdf", pdf, "application/pdf")},
    )
    assert r.status_code == 200 and r.json()["document_file_id"]
    assert (
        client.delete(f"{API}/insurance-policies/{pol['id']}", headers=oa.headers).status_code
        == 204
    )
    assert (
        client.get(f"{API}/insurance-policies/{pol['id']}", headers=oa.headers).status_code == 404
    )
    other = signup(client, company="Other")
    assert client.get(f"{API}/insurance-policies", headers=other.headers).json()["total"] == 0
