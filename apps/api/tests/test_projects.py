from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.common.enums import Role
from tests.helpers import (
    API,
    add_members,
    create_contract,
    create_contractor,
    create_project,
    make_user,
    signup,
)


def test_admin_creates_project_and_code_is_unique(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa, code="gt-01", name="Gulshan Tower")
    assert p["code"] == "GT-01"  # normalised to upper case
    assert p["status"] == "active"
    dup = client.post(
        f"{API}/projects",
        headers=oa.headers,
        json={
            "code": "GT-01",
            "name": "Other",
            "start_date": "2026-01-01",
            "expected_end_date": "2026-12-31",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "PROJECT_CODE_TAKEN"


def test_project_dates_validated(client: TestClient) -> None:
    oa = signup(client)
    r = client.post(
        f"{API}/projects",
        headers=oa.headers,
        json={
            "code": "X",
            "name": "X",
            "start_date": "2026-05-01",
            "expected_end_date": "2026-01-01",
        },
    )
    assert r.status_code == 422


def test_site_manager_sees_only_assigned_projects(client: TestClient, db: Session) -> None:
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    a = create_project(client, oa)
    b = create_project(client, oa)

    assert client.get(f"{API}/projects", headers=sm.headers).json()["total"] == 0
    assert client.get(f"{API}/projects/{a['id']}", headers=sm.headers).status_code == 404

    add_members(client, oa, a["id"], sm.user_id)
    listing = client.get(f"{API}/projects", headers=sm.headers).json()
    assert [p["id"] for p in listing["items"]] == [a["id"]]
    assert client.get(f"{API}/projects/{b['id']}", headers=sm.headers).status_code == 404

    me = client.get(f"{API}/me", headers=sm.headers).json()
    assert me["project_ids"] == [a["id"]]


def test_only_admin_creates_or_edits_projects(client: TestClient, db: Session) -> None:
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    p = create_project(client, oa)
    add_members(client, oa, p["id"], sm.user_id)
    body = {"code": "Z", "name": "Z", "start_date": "2026-01-01", "expected_end_date": "2026-02-01"}
    assert client.post(f"{API}/projects", headers=sm.headers, json=body).status_code == 403
    assert (
        client.patch(
            f"{API}/projects/{p['id']}", headers=sm.headers, json={"name": "X"}
        ).status_code
        == 403
    )
    ok = client.patch(f"{API}/projects/{p['id']}", headers=oa.headers, json={"status": "on_hold"})
    assert ok.json()["status"] == "on_hold"


def test_members_must_be_sm_or_viewer(client: TestClient, db: Session) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    r = client.put(
        f"{API}/projects/{p['id']}/members",
        headers=oa.headers,
        json={"user_ids": [str(oa.user_id)]},
    )
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_MEMBERS"


def test_viewer_reads_but_cannot_write(client: TestClient, db: Session) -> None:
    oa = signup(client)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    p = create_project(client, oa)
    add_members(client, oa, p["id"], vw.user_id)
    assert client.get(f"{API}/projects/{p['id']}/milestones", headers=vw.headers).status_code == 200
    r = client.post(
        f"{API}/projects/{p['id']}/milestones",
        headers=vw.headers,
        json={"name": "M", "weight_pct": "10"},
    )
    assert r.status_code == 403


def test_ppe_requirements(client: TestClient, db: Session) -> None:
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    p = create_project(client, oa)
    add_members(client, oa, p["id"], sm.user_id)
    r = client.put(
        f"{API}/projects/{p['id']}/ppe-requirements",
        headers=sm.headers,
        json={"items": ["vest", "helmet", "vest"]},
    )
    assert r.json()["items"] == ["helmet", "vest"]
    assert client.get(f"{API}/projects/{p['id']}/ppe-requirements", headers=oa.headers).json()[
        "items"
    ] == ["helmet", "vest"]


def test_milestone_weights_capped_at_100(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    url = f"{API}/projects/{p['id']}/milestones"
    m1 = client.post(url, headers=oa.headers, json={"name": "Foundation", "weight_pct": "60"})
    assert m1.status_code == 201
    over = client.post(url, headers=oa.headers, json={"name": "Structure", "weight_pct": "50"})
    assert over.status_code == 400
    assert over.json()["error"]["code"] == "MILESTONE_WEIGHTS_INVALID"

    client.post(url, headers=oa.headers, json={"name": "Structure", "weight_pct": "30"})
    listing = client.get(url, headers=oa.headers).json()
    assert listing["weights_total"] == "90.00"
    assert listing["weights_valid"] is False

    # editing the existing milestone excludes its own weight from the check
    fix = client.patch(
        f"{API}/milestones/{m1.json()['id']}", headers=oa.headers, json={"weight_pct": "70"}
    )
    assert fix.status_code == 200
    assert client.get(url, headers=oa.headers).json()["weights_valid"] is True


def test_tasks_links_validated_and_overdue_flag(client: TestClient) -> None:
    oa = signup(client)
    p1 = create_project(client, oa)
    p2 = create_project(client, oa)
    m1 = client.post(
        f"{API}/projects/{p1['id']}/milestones",
        headers=oa.headers,
        json={"name": "M", "weight_pct": "50"},
    ).json()
    m2 = client.post(
        f"{API}/projects/{p2['id']}/milestones",
        headers=oa.headers,
        json={"name": "M", "weight_pct": "50"},
    ).json()
    ct = create_contractor(client, oa)
    c2 = create_contract(client, oa, ct["id"], p2["id"])

    url = f"{API}/projects/{p1['id']}/tasks"
    wrong_ms = client.post(url, headers=oa.headers, json={"milestone_id": m2["id"], "name": "T"})
    assert wrong_ms.json()["error"]["code"] == "MILESTONE_PROJECT_MISMATCH"
    wrong_c = client.post(
        url,
        headers=oa.headers,
        json={"milestone_id": m1["id"], "contract_id": c2["id"], "name": "T"},
    )
    assert wrong_c.json()["error"]["code"] == "CONTRACT_PROJECT_MISMATCH"

    late = client.post(
        url,
        headers=oa.headers,
        json={"milestone_id": m1["id"], "name": "Late", "planned_end": "2026-01-15"},
    ).json()
    assert late["is_overdue"] is True
    assert late["progress_pct"] == "0.00"
    overdue = client.get(url, headers=oa.headers, params={"overdue": True}).json()
    assert [t["id"] for t in overdue] == [late["id"]]


def test_archive_milestone_archives_tasks(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    m = client.post(
        f"{API}/projects/{p['id']}/milestones",
        headers=oa.headers,
        json={"name": "M", "weight_pct": "10"},
    ).json()
    client.post(
        f"{API}/projects/{p['id']}/tasks",
        headers=oa.headers,
        json={"milestone_id": m["id"], "name": "T"},
    )
    assert client.delete(f"{API}/milestones/{m['id']}", headers=oa.headers).status_code == 204
    assert client.get(f"{API}/projects/{p['id']}/tasks", headers=oa.headers).json() == []


def test_archived_project_disappears(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    assert client.delete(f"{API}/projects/{p['id']}", headers=oa.headers).status_code == 204
    assert client.get(f"{API}/projects/{p['id']}", headers=oa.headers).status_code == 404
    assert client.get(f"{API}/projects", headers=oa.headers).json()["total"] == 0
