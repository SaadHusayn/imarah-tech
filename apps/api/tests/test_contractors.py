from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.common.enums import Role
from tests.helpers import (
    API,
    add_members,
    contractor_actor,
    create_contract,
    create_contractor,
    create_project,
    make_user,
    signup,
)


def test_contractor_crud_and_cnic(client: TestClient) -> None:
    oa = signup(client)
    c = create_contractor(client, oa, cnic="4210112345671")
    assert c["cnic"] == "42101-1234567-1"
    dup = client.post(
        f"{API}/contractors",
        headers=oa.headers,
        json={"type": "individual", "name": "Other", "cnic": "42101-1234567-1"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CNIC_TAKEN"

    firm = client.post(f"{API}/contractors", headers=oa.headers, json={"type": "firm", "name": "R"})
    assert firm.status_code == 422  # firm needs company_name

    bad = client.post(
        f"{API}/contractors",
        headers=oa.headers,
        json={"type": "individual", "name": "X", "cnic": "123"},
    )
    assert bad.status_code == 422


def test_contractor_login_once(client: TestClient) -> None:
    oa = signup(client)
    c = create_contractor(client, oa)
    ct = contractor_actor(client, oa, c["id"])
    me = client.get(f"{API}/me", headers=ct.headers).json()
    assert me["role"] == "contractor"
    assert me["contractor_id"] == c["id"]

    again = client.post(
        f"{API}/contractors/{c['id']}/login", headers=oa.headers, json={"email": "x2@example.com"}
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "CONTRACTOR_HAS_LOGIN"
    detail = client.get(f"{API}/contractors/{c['id']}", headers=oa.headers).json()
    assert detail["login_email"] == ct.email


def test_contract_balance_and_payments(client: TestClient, db: Session) -> None:
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    p = create_project(client, oa)
    add_members(client, oa, p["id"], sm.user_id)
    c = create_contractor(client, oa)
    contract = create_contract(client, sm, c["id"], p["id"], agreed_amount="250000.00")
    assert contract["balance"] == "250000.00"

    pay_url = f"{API}/contracts/{contract['id']}/payments"
    body = {"paid_on": "2026-03-01", "amount": "100000.00", "method": "bank", "reference": "TX1"}
    assert client.post(pay_url, headers=sm.headers, json=body).status_code == 403  # OA only (P1)
    pay = client.post(pay_url, headers=oa.headers, json=body)
    assert pay.status_code == 201
    got = client.get(f"{API}/contracts/{contract['id']}", headers=sm.headers).json()
    assert got["paid_amount"] == "100000.00"
    assert got["balance"] == "150000.00"

    # contract with payments can't be archived, only cancelled
    arch = client.delete(f"{API}/contracts/{contract['id']}", headers=oa.headers)
    assert arch.status_code == 409

    assert (
        client.delete(
            f"{API}/contractor-payments/{pay.json()['id']}", headers=oa.headers
        ).status_code
        == 204
    )
    assert (
        client.get(f"{API}/contracts/{contract['id']}", headers=oa.headers).json()["balance"]
        == "250000.00"
    )


def test_no_payment_on_cancelled_contract(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    c = create_contractor(client, oa)
    contract = create_contract(client, oa, c["id"], p["id"], status="cancelled")
    r = client.post(
        f"{API}/contracts/{contract['id']}/payments",
        headers=oa.headers,
        json={"paid_on": "2026-03-01", "amount": "1.00", "method": "cash"},
    )
    assert r.json()["error"]["code"] == "CONTRACT_CANCELLED"


def test_site_manager_contracts_limited_to_assigned_projects(
    client: TestClient, db: Session
) -> None:
    oa = signup(client)
    sm = make_user(db, oa.org_id, Role.SITE_MANAGER)
    mine = create_project(client, oa)
    other = create_project(client, oa)
    add_members(client, oa, mine["id"], sm.user_id)
    c = create_contractor(client, oa)
    create_contract(client, oa, c["id"], other["id"])
    r = client.post(
        f"{API}/contracts",
        headers=sm.headers,
        json={
            "contractor_id": c["id"],
            "project_id": other["id"],
            "title": "X",
            "agreed_amount": "1",
        },
    )
    assert r.status_code == 404
    assert client.get(f"{API}/contracts", headers=sm.headers).json()["total"] == 0


def test_contractor_sees_only_own(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    mine = create_contractor(client, oa)
    theirs = create_contractor(client, oa)
    create_contract(client, oa, mine["id"], p["id"])
    create_contract(client, oa, theirs["id"], p["id"])
    ct = contractor_actor(client, oa, mine["id"])

    contracts = client.get(f"{API}/contracts", headers=ct.headers).json()
    assert {x["contractor_id"] for x in contracts["items"]} == {mine["id"]}
    contractors = client.get(f"{API}/contractors", headers=ct.headers).json()
    assert [x["id"] for x in contractors["items"]] == [mine["id"]]
    assert client.get(f"{API}/contractors/{theirs['id']}", headers=ct.headers).status_code == 404
    # contractor sees the project through its contract (derived scope)
    assert client.get(f"{API}/projects/{p['id']}", headers=ct.headers).status_code == 200
    assert (
        client.post(
            f"{API}/contractors", headers=ct.headers, json={"type": "individual", "name": "X"}
        ).status_code
        == 403
    )


def test_viewer_has_no_contractor_access(client: TestClient, db: Session) -> None:
    oa = signup(client)
    vw = make_user(db, oa.org_id, Role.VIEWER)
    assert client.get(f"{API}/contractors", headers=vw.headers).status_code == 403
    assert client.get(f"{API}/contracts", headers=vw.headers).status_code == 403


def test_cannot_archive_contractor_with_active_contract(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    c = create_contractor(client, oa)
    create_contract(client, oa, c["id"], p["id"], status="active")
    r = client.delete(f"{API}/contractors/{c['id']}", headers=oa.headers)
    assert r.json()["error"]["code"] == "CONTRACTOR_HAS_ACTIVE_CONTRACTS"
