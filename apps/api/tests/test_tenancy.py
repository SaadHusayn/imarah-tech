"""NFR-02: organizations are isolated. Extended every phase for new resources."""

import io

from fastapi.testclient import TestClient
from PIL import Image

from tests.helpers import API, signup


def _jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), (0, 120, 0)).save(buf, format="JPEG")
    return buf.getvalue()


def test_users_are_isolated(client: TestClient) -> None:
    a = signup(client, company="Org A")
    b = signup(client, company="Org B")

    a_list = client.get(f"{API}/users", headers=a.headers).json()
    assert {u["id"] for u in a_list["items"]} == {str(a.user_id)}

    # Cross-org access looks like "not found", never "forbidden".
    assert client.get(f"{API}/users/{b.user_id}", headers=a.headers).status_code == 404
    patch = client.patch(f"{API}/users/{b.user_id}", headers=a.headers, json={"full_name": "pwn"})
    assert patch.status_code == 404
    reset = client.post(f"{API}/users/{b.user_id}/reset-password", headers=a.headers)
    assert reset.status_code == 404


def test_org_endpoint_returns_own_org(client: TestClient) -> None:
    a = signup(client, company="Org A")
    b = signup(client, company="Org B")
    assert client.get(f"{API}/org", headers=a.headers).json()["id"] == str(a.org_id)
    assert client.get(f"{API}/org", headers=b.headers).json()["id"] == str(b.org_id)


def test_files_are_isolated(client: TestClient) -> None:
    a = signup(client, company="Org A")
    b = signup(client, company="Org B")
    up = client.post(
        f"{API}/org/logo", headers=a.headers, files={"file": ("l.jpg", _jpeg(), "image/jpeg")}
    )
    file_id = up.json()["logo_file_id"]
    assert client.get(f"{API}/files/{file_id}/url", headers=a.headers).status_code == 200
    assert client.get(f"{API}/files/{file_id}/url", headers=b.headers).status_code == 404


def test_phase1_resources_are_isolated(client: TestClient) -> None:
    from tests.helpers import create_contract, create_contractor, create_project, create_worker

    a = signup(client, company="Org A")
    b = signup(client, company="Org B")
    p = create_project(client, a)
    c = create_contractor(client, a)
    k = create_contract(client, a, c["id"], p["id"])
    w = create_worker(client, a)

    for url in (
        f"{API}/projects/{p['id']}",
        f"{API}/projects/{p['id']}/milestones",
        f"{API}/contractors/{c['id']}",
        f"{API}/contracts/{k['id']}",
        f"{API}/workers/{w['id']}",
        f"{API}/workers/{w['id']}/assignments",
    ):
        assert client.get(url, headers=b.headers).status_code == 404, url
    for url in (f"{API}/projects", f"{API}/contractors", f"{API}/contracts", f"{API}/workers"):
        assert client.get(url, headers=b.headers).json()["total"] == 0, url
    # B cannot attach A's contractor to its own project, nor assign A's worker
    pb = create_project(client, b)
    r = client.post(
        f"{API}/contracts",
        headers=b.headers,
        json={"contractor_id": c["id"], "project_id": pb["id"], "title": "x", "agreed_amount": "1"},
    )
    assert r.status_code == 404
    r = client.post(
        f"{API}/workers/{w['id']}/assignments",
        headers=b.headers,
        json={"project_id": pb["id"], "start_date": "2026-02-01"},
    )
    assert r.status_code == 404


def test_phase2_to_6_resources_are_isolated(client: TestClient) -> None:
    """Org B probes every Phase 2–6 resource of org A: always 404 / empty, never data."""
    from tests.helpers import create_project, create_worker

    a = signup(client, company="Org A")
    b = signup(client, company="Org B")
    p = create_project(client, a)
    w = create_worker(client, a)
    client.post(
        f"{API}/workers/{w['id']}/assignments",
        headers=a.headers,
        json={"project_id": p["id"], "start_date": "2026-11-02"},
    )
    day = "2026-11-10"
    client.put(
        f"{API}/projects/{p['id']}/attendance/{day}",
        headers=a.headers,
        json={"records": [{"worker_id": w["id"], "status": "present"}]},
    )
    run = client.post(
        f"{API}/projects/{p['id']}/payroll-runs", headers=a.headers, json={"period_date": day}
    ).json()
    mat = client.post(
        f"{API}/materials",
        headers=a.headers,
        json={"name": "Steel", "category": "steel", "unit": "kg"},
    ).json()
    pol = client.post(
        f"{API}/insurance-policies",
        headers=a.headers,
        json={
            "scope": "project",
            "project_id": p["id"],
            "policy_type": "car",
            "provider": "EFU",
            "policy_number": "T-1",
            "start_date": "2026-01-01",
            "end_date": "2027-01-01",
        },
    ).json()
    ms = client.post(
        f"{API}/projects/{p['id']}/milestones",
        headers=a.headers,
        json={"name": "M", "weight_pct": "100"},
    ).json()
    task = client.post(
        f"{API}/projects/{p['id']}/tasks",
        headers=a.headers,
        json={"milestone_id": ms["id"], "name": "T"},
    ).json()
    vio = client.post(
        f"{API}/projects/{p['id']}/violations",
        headers=a.headers,
        json={"violation_types": ["no_helmet"], "detected_at": "2026-11-10T10:00:00+05:00"},
    ).json()
    inc = client.post(
        f"{API}/projects/{p['id']}/incidents",
        headers=a.headers,
        json={
            "type": "near_miss",
            "severity": "low",
            "occurred_at": "2026-11-10T10:00:00+05:00",
            "description": "x",
        },
    ).json()
    dev = client.post(
        f"{API}/cv-devices",
        headers=a.headers,
        json={"name": "Laptop", "project_ids": [p["id"]]},
    ).json()["device"]
    notes = client.get(f"{API}/notifications", headers=a.headers).json()["items"]
    assert notes, "A's violation should have notified A"
    pid = p["id"]
    rng = {"project_id": pid, "from": day, "to": day}

    for url, params in (
        (f"{API}/projects/{pid}/attendance/{day}", None),
        (f"{API}/projects/{pid}/attendance", {"from": day, "to": day}),
        (f"{API}/projects/{pid}/payroll-runs", None),
        (f"{API}/payroll-runs/{run['id']}", None),
        (f"{API}/payroll-runs/{run['id']}/export.csv", None),
        (f"{API}/workers/{w['id']}/advances", None),
        (f"{API}/projects/{pid}/stock", None),
        (f"{API}/projects/{pid}/material-transactions", None),
        (f"{API}/insurance-policies/{pol['id']}", None),
        (f"{API}/projects/{pid}/uninsured-workers", None),
        (f"{API}/projects/{pid}/progress", None),
        (f"{API}/tasks/{task['id']}/progress-updates", None),
        (f"{API}/projects/{pid}/daily-reports/{day}", None),
        (f"{API}/violations/{vio['id']}", None),
        (f"{API}/incidents/{inc['id']}", None),
        (f"{API}/projects/{pid}/safety-summary", {"from": day, "to": day}),
        (f"{API}/projects/{pid}/cv-status", None),
        (f"{API}/projects/{pid}/overview", None),
        (f"{API}/reports/attendance", rng),
        (f"{API}/reports/materials", rng),
        (f"{API}/reports/progress", rng),
        (f"{API}/reports/safety", rng),
        (f"{API}/reports/payroll/{run['id']}", None),
        (f"{API}/reports/project-summary/{pid}", None),
        (f"{API}/payroll-lines/{run['lines'][0]['id']}/payslip.pdf", None),
    ):
        r = client.get(url, headers=b.headers, params=params)
        assert r.status_code == 404, (url, r.status_code)

    # writes across orgs are refused the same way
    for method, url, body in (
        ("PATCH", f"{API}/materials/{mat['id']}", {"name": "x"}),
        ("PATCH", f"{API}/insurance-policies/{pol['id']}", {"provider": "x"}),
        ("PATCH", f"{API}/violations/{vio['id']}", {"status": "dismissed"}),
        ("PATCH", f"{API}/incidents/{inc['id']}", {"status": "closed"}),
        ("PATCH", f"{API}/cv-devices/{dev['id']}", {"name": "x"}),
        ("POST", f"{API}/cv-devices/{dev['id']}/rotate-key", None),
        ("POST", f"{API}/payroll-runs/{run['id']}/regenerate", None),
        (
            "POST",
            f"{API}/tasks/{task['id']}/progress-updates",
            {"new_pct": "5", "effective_date": day},
        ),
        ("POST", f"{API}/notifications/{notes[0]['id']}/read", None),
    ):
        r = client.request(method, url, headers=b.headers, json=body)
        assert r.status_code == 404, (method, url, r.status_code)

    # lists and dashboards show nothing of A
    assert client.get(f"{API}/materials", headers=b.headers).json() == []
    assert client.get(f"{API}/insurance-policies", headers=b.headers).json()["total"] == 0
    assert client.get(f"{API}/cv-devices", headers=b.headers).json() == []
    assert client.get(f"{API}/notifications", headers=b.headers).json()["total"] == 0
    assert (
        client.get(f"{API}/reports/contractor-ledger", headers=b.headers).json()["contracts"] == []
    )
    assert client.get(f"{API}/reports/insurance", headers=b.headers).json()["policies"] == []
    assert client.get(f"{API}/dashboard", headers=b.headers).json()["projects"] == []


def test_rate_limits(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.core.config import get_settings
    from app.core.ratelimit import limiter

    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    limiter.reset()
    try:
        bad = {"email": "nobody@example.com", "password": "wrong-password-1"}
        codes = [client.post(f"{API}/auth/login", json=bad).status_code for _ in range(11)]
        assert codes[:10] == [401] * 10 and codes[10] == 429
        r = client.post(f"{API}/auth/login", json=bad)
        assert r.json()["error"]["code"] == "RATE_LIMITED" and int(r.headers["retry-after"]) > 0
        keys = [
            client.get(f"{API}/integrations/cv/config", headers={"X-API-Key": "cvk_bad_key"})
            for _ in range(31)
        ]
        assert keys[0].status_code == 401 and keys[-1].status_code == 429
    finally:
        limiter.reset()


def test_security_headers(client: TestClient) -> None:
    a = signup(client)
    r = client.get(f"{API}/me", headers=a.headers)
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
