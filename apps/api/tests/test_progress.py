from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.audit import AuditLog
from app.common.enums import Role
from app.modules.orgs.service import org_today
from tests.helpers import API, add_members, create_project, create_worker, make_user, signup


def _plan(client: TestClient, oa, p):  # type: ignore[no-untyped-def]
    m1 = client.post(
        f"{API}/projects/{p['id']}/milestones",
        headers=oa.headers,
        json={"name": "Foundation", "weight_pct": "40"},
    ).json()
    m2 = client.post(
        f"{API}/projects/{p['id']}/milestones",
        headers=oa.headers,
        json={"name": "Structure", "weight_pct": "60"},
    ).json()
    t1 = client.post(
        f"{API}/projects/{p['id']}/tasks",
        headers=oa.headers,
        json={"milestone_id": m1["id"], "name": "Excavation", "weight": "1"},
    ).json()
    t2 = client.post(
        f"{API}/projects/{p['id']}/tasks",
        headers=oa.headers,
        json={"milestone_id": m1["id"], "name": "Footings", "weight": "3"},
    ).json()
    t3 = client.post(
        f"{API}/projects/{p['id']}/tasks",
        headers=oa.headers,
        json={"milestone_id": m2["id"], "name": "Columns", "planned_end": "2026-02-01"},
    ).json()
    return t1, t2, t3


def _update(client: TestClient, actor, task_id: str, pct: str, day: str):  # type: ignore[no-untyped-def]
    return client.post(
        f"{API}/tasks/{task_id}/progress-updates",
        headers=actor.headers,
        json={"new_pct": pct, "effective_date": day},
    )


def test_rollup_weights(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    t1, t2, t3 = _plan(client, oa, p)
    _update(client, oa, t1["id"], "100", "2026-11-01")
    _update(client, oa, t2["id"], "50", "2026-11-02")
    _update(client, oa, t3["id"], "10", "2026-11-03")
    prog = client.get(f"{API}/projects/{p['id']}/progress", headers=oa.headers).json()
    ms = {m["name"]: m for m in prog["milestones"]}
    assert ms["Foundation"]["progress_pct"] == "62.5"  # (1×100 + 3×50) / 4
    assert ms["Structure"]["progress_pct"] == "10.0"
    assert prog["progress_pct"] == "31.0"  # 0.4×62.5 + 0.6×10
    assert prog["overdue_tasks"] == 1  # Columns, planned end in the past, not done
    excavation = next(t for t in ms["Foundation"]["tasks"] if t["name"] == "Excavation")
    assert excavation["status"] == "done"


def test_latest_effective_date_wins_and_contradiction_warning(
    client: TestClient, db: Session
) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    t1, _, _ = _plan(client, oa, p)
    _update(client, oa, t1["id"], "30", "2026-11-10")
    late = _update(client, oa, t1["id"], "60", "2026-11-05")  # backdated, higher than a later one
    body = late.json()
    assert body["update"]["is_late"] is True and body["update"]["previous_pct"] == "0.00"
    assert body["warning"] and "2026-11-10" in body["warning"]
    task = client.get(f"{API}/tasks/{t1['id']}", headers=oa.headers).json()
    assert task["progress_pct"] == "30.00" and task["status"] == "in_progress"
    history = client.get(f"{API}/tasks/{t1['id']}/progress-updates", headers=oa.headers).json()
    assert [h["effective_date"] for h in history] == ["2026-11-10", "2026-11-05"]
    future = _update(client, oa, t1["id"], "40", str(org_today(db, oa.org_id) + timedelta(days=1)))
    assert future.json()["error"]["code"] == "FUTURE_DATE"


def test_only_managers_record_progress(client: TestClient, db: Session) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    t1, _, _ = _plan(client, oa, p)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    add_members(client, oa, p["id"], vw.user_id)
    assert _update(client, vw, t1["id"], "10", "2026-11-01").status_code == 403
    assert client.get(f"{API}/projects/{p['id']}/progress", headers=vw.headers).status_code == 200


def test_dpr_prefill_submit_lock_reopen(client: TestClient, db: Session) -> None:
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    p = create_project(client, oa)
    add_members(client, oa, p["id"], sm.user_id)
    t1, _, _ = _plan(client, oa, p)
    day = "2026-11-12"
    w1 = create_worker(client, oa, trade="mason")
    w2 = create_worker(client, oa, trade="helper")
    for w in (w1, w2):
        client.post(
            f"{API}/workers/{w['id']}/assignments",
            headers=oa.headers,
            json={"project_id": p["id"], "start_date": "2026-11-01"},
        )
    client.put(
        f"{API}/projects/{p['id']}/attendance/{day}",
        headers=sm.headers,
        json={
            "records": [
                {"worker_id": w1["id"], "status": "present"},
                {"worker_id": w2["id"], "status": "half_day"},
            ]
        },
    )
    m = client.post(
        f"{API}/materials",
        headers=oa.headers,
        json={"name": "Cement", "category": "cement", "unit": "bag"},
    ).json()
    client.post(
        f"{API}/projects/{p['id']}/material-transactions",
        headers=sm.headers,
        json={"type": "received", "material_id": m["id"], "quantity": "50", "txn_date": day},
    )
    client.post(
        f"{API}/projects/{p['id']}/material-transactions",
        headers=sm.headers,
        json={"type": "consumed", "material_id": m["id"], "quantity": "12", "txn_date": day},
    )
    _update(client, sm, t1["id"], "40", day)

    url = f"{API}/projects/{p['id']}/daily-reports/{day}"
    draft = client.get(url, headers=sm.headers).json()
    assert draft["id"] is None and draft["editable"] is True
    assert draft["manpower"]["total_present"] == 1 and draft["manpower"]["total_half_day"] == 1
    assert {g["label"] for g in draft["manpower"]["by_trade"]} == {"Mason", "Helper"}
    assert draft["materials_used"][0]["quantity"] == "12.000"
    assert draft["task_updates"][0]["new_pct"] == "40.00"

    saved = client.put(
        url,
        headers=sm.headers,
        json={
            "summary": "Footing excavation done",
            "weather": "hot",
            "issues": [{"category": "material_shortage", "description": "Sand late"}],
        },
    ).json()
    assert saved["status"] == "draft" and saved["is_late"] is True
    no_summary_ok = client.post(f"{API}/daily-reports/{saved['id']}/submit", headers=sm.headers)
    assert no_summary_ok.json()["status"] == "submitted"

    # attendance edited after submit: the report keeps its snapshot
    client.put(
        f"{API}/projects/{p['id']}/attendance/{day}",
        headers=sm.headers,
        json={"records": [{"worker_id": w2["id"], "status": "absent"}]},
    )
    frozen = client.get(url, headers=sm.headers).json()
    assert frozen["manpower"]["total_half_day"] == 1 and frozen["editable"] is False
    locked = client.put(url, headers=sm.headers, json={"summary": "x"})
    assert locked.json()["error"]["code"] == "DPR_LOCKED"

    assert (
        client.post(
            f"{API}/daily-reports/{saved['id']}/reopen",
            headers=sm.headers,
            json={"reason": "typo fix"},
        ).status_code
        == 403
    )
    reopened = client.post(
        f"{API}/daily-reports/{saved['id']}/reopen",
        headers=oa.headers,
        json={"reason": "fix weather"},
    )
    assert (
        reopened.json()["status"] == "draft" and reopened.json()["reopen_reason"] == "fix weather"
    )
    audits = db.scalar(
        select(func.count()).select_from(AuditLog).where(AuditLog.entity_type == "daily_report")
    )
    assert audits == 1


def test_dpr_list_marks_missing_days(client: TestClient, db: Session) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    w = create_worker(client, oa)
    client.post(
        f"{API}/workers/{w['id']}/assignments",
        headers=oa.headers,
        json={"project_id": p["id"], "start_date": "2026-11-01"},
    )
    for d in ("2026-11-10", "2026-11-11"):
        client.put(
            f"{API}/projects/{p['id']}/attendance/{d}",
            headers=oa.headers,
            json={"records": [{"worker_id": w["id"], "status": "present"}]},
        )
    client.put(
        f"{API}/projects/{p['id']}/daily-reports/2026-11-10",
        headers=oa.headers,
        json={"summary": "ok"},
    )
    rows = client.get(
        f"{API}/projects/{p['id']}/daily-reports",
        headers=oa.headers,
        params={"from": "2026-11-09", "to": "2026-11-12"},
    ).json()
    assert [(r["report_date"], r["status"]) for r in rows] == [
        ("2026-11-11", None),
        ("2026-11-10", "draft"),
    ]
    assert rows[0]["headcount"] == 1


def test_dpr_submit_requires_summary(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    r = client.put(
        f"{API}/projects/{p['id']}/daily-reports/2026-11-10",
        headers=oa.headers,
        json={"weather": "rain"},
    ).json()
    assert (
        client.post(f"{API}/daily-reports/{r['id']}/submit", headers=oa.headers).json()["error"][
            "code"
        ]
        == "SUMMARY_REQUIRED"
    )
