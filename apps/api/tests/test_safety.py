import io

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.common.enums import Role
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

T = "2026-11-10T10:30:00+05:00"


def _violation(client: TestClient, actor, project_id: str, **kw):  # type: ignore[no-untyped-def]
    body = {"violation_types": ["no_helmet"], "detected_at": T} | kw
    return client.post(f"{API}/projects/{project_id}/violations", headers=actor.headers, json=body)


def test_manual_violation_tag_and_workflow(client: TestClient, db: Session) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    c = create_contractor(client, oa)
    w = create_worker(client, oa, contractor_id=c["id"])
    anon = _violation(
        client,
        oa,
        p["id"],
        violation_types=["no_vest", "no_helmet", "no_vest"],
        description="Near crane",
    )
    assert anon.status_code == 201
    v = anon.json()
    assert (
        v["worker_id"] is None
        and v["violation_types"] == ["no_helmet", "no_vest"]
        and v["source"] == "manual"
    )

    tagged = client.patch(
        f"{API}/violations/{v['id']}", headers=oa.headers, json={"worker_id": w["id"]}
    ).json()
    assert (
        tagged["worker_name"] == w["full_name"] and tagged["contractor_id"] == c["id"]
    )  # BR-SAF-1
    ack = client.patch(
        f"{API}/violations/{v['id']}", headers=oa.headers, json={"status": "acknowledged"}
    ).json()
    assert ack["status"] == "acknowledged" and ack["reviewed_at"]
    done = client.patch(
        f"{API}/violations/{v['id']}",
        headers=oa.headers,
        json={"status": "resolved", "resolution_note": "Warned"},
    )
    assert done.json()["status"] == "resolved"
    back = client.patch(f"{API}/violations/{v['id']}", headers=oa.headers, json={"status": "open"})
    assert back.status_code == 409

    buf = io.BytesIO()
    Image.new("RGB", (120, 90), (10, 10, 10)).save(buf, format="JPEG")
    snap = client.post(
        f"{API}/violations/{v['id']}/snapshot",
        headers=oa.headers,
        files={"file": ("s.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert snap.json()["snapshot_thumb_url"].startswith("memory://")
    assert [
        x["id"]
        for x in client.get(f"{API}/workers/{w['id']}/violations", headers=oa.headers).json()
    ] == [v["id"]]


def test_contractor_sees_only_own_crew(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    mine = create_contractor(client, oa)
    create_contract(client, oa, mine["id"], p["id"])
    ct = contractor_actor(client, oa, mine["id"])
    own = create_worker(client, ct)
    other = create_worker(client, oa)
    _violation(client, oa, p["id"], worker_id=own["id"])
    _violation(client, oa, p["id"], worker_id=other["id"])
    _violation(client, oa, p["id"])
    seen = client.get(f"{API}/projects/{p['id']}/violations", headers=ct.headers).json()
    assert [x["worker_id"] for x in seen] == [own["id"]]
    assert seen[0]["can_edit"] is False
    assert _violation(client, ct, p["id"], worker_id=own["id"]).status_code == 403


def test_incident_lifecycle(client: TestClient, db: Session) -> None:
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    p = create_project(client, oa)
    add_members(client, oa, p["id"], sm.user_id)
    w = create_worker(client, oa)
    v = _violation(client, sm, p["id"], worker_id=w["id"], violation_types=["no_harness"]).json()
    r = client.post(
        f"{API}/projects/{p['id']}/incidents",
        headers=sm.headers,
        json={
            "type": "injury",
            "severity": "high",
            "occurred_at": T,
            "location": "3rd floor slab edge",
            "description": "Slipped from scaffold",
            "immediate_action": "First aid, hospital",
            "violation_id": v["id"],
            "workers": [{"worker_id": w["id"], "injury_description": "Sprained ankle"}],
        },
    )
    assert r.status_code == 201, r.text
    inc = r.json()
    assert inc["workers"][0]["injury_description"] == "Sprained ankle" and inc["status"] == "open"
    assert (
        client.patch(
            f"{API}/incidents/{inc['id']}", headers=sm.headers, json={"status": "investigating"}
        ).json()["status"]
        == "investigating"
    )
    closed = client.patch(
        f"{API}/incidents/{inc['id']}", headers=sm.headers, json={"status": "closed"}
    ).json()
    assert closed["closed_at"]
    edit = client.patch(
        f"{API}/incidents/{inc['id']}", headers=sm.headers, json={"description": "changed"}
    )
    assert edit.json()["error"]["code"] == "INCIDENT_CLOSED"


def test_summary(client: TestClient, db: Session) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    workers = [create_worker(client, oa) for _ in range(4)]
    for w in workers:
        client.post(
            f"{API}/workers/{w['id']}/assignments",
            headers=oa.headers,
            json={"project_id": p["id"], "start_date": "2026-11-01"},
        )
    client.put(
        f"{API}/projects/{p['id']}/attendance/2026-11-10",
        headers=oa.headers,
        json={"records": [{"worker_id": w["id"], "status": "present"} for w in workers]},
    )
    a = workers[0]["id"]
    _violation(client, oa, p["id"], worker_id=a)
    _violation(
        client,
        oa,
        p["id"],
        worker_id=a,
        violation_types=["no_vest"],
        detected_at="2026-11-10T14:00:00+05:00",
    )
    _violation(client, oa, p["id"])  # anonymous
    dismissed = _violation(client, oa, p["id"], worker_id=workers[1]["id"]).json()
    client.patch(
        f"{API}/violations/{dismissed['id']}", headers=oa.headers, json={"status": "dismissed"}
    )
    client.post(
        f"{API}/projects/{p['id']}/incidents",
        headers=oa.headers,
        json={
            "type": "injury",
            "severity": "low",
            "occurred_at": "2026-11-08T09:00:00+05:00",
            "description": "Cut",
        },
    )
    s = client.get(
        f"{API}/projects/{p['id']}/safety-summary",
        headers=oa.headers,
        params={"from": "2026-11-01", "to": "2026-11-15"},
    ).json()
    assert s["violations"] == 3  # dismissed excluded
    assert {r["key"]: r["count"] for r in s["by_type"]} == {"no_helmet": 2, "no_vest": 1}
    assert s["repeat_offenders"][0]["count"] == 2
    day = next(d for d in s["compliance_by_day"] if d["day"] == "2026-11-10")
    assert day == {"day": "2026-11-10", "headcount": 4, "violators": 2, "compliance_pct": "50.0"}
    assert (
        s["incidents"] == 1 and s["open_incidents"] == 1 and s["days_since_last_injury"] is not None
    )
    assert s["anonymous_share_pct"] == "33.3"


def test_viewer_reads_only(client: TestClient, db: Session) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    add_members(client, oa, p["id"], vw.user_id)
    _violation(client, oa, p["id"])
    assert len(client.get(f"{API}/projects/{p['id']}/violations", headers=vw.headers).json()) == 1
    assert _violation(client, vw, p["id"]).status_code == 403
    other = signup(client, company="Other")
    assert (
        client.get(f"{API}/projects/{p['id']}/violations", headers=other.headers).status_code == 404
    )
