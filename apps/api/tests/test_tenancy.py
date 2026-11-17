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
