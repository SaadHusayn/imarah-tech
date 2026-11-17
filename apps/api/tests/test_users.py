from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.common.enums import Role
from tests.helpers import API, make_user, signup


def test_admin_creates_user_who_must_change_password(client: TestClient) -> None:
    owner = signup(client)
    r = client.post(
        f"{API}/users",
        headers=owner.headers,
        json={"email": "sm@example.com", "full_name": "Site Manager", "role": "site_manager"},
    )
    assert r.status_code == 201, r.text
    temp = r.json()["temp_password"]
    assert r.json()["user"]["must_change_password"] is True

    login = client.post(f"{API}/auth/login", json={"email": "sm@example.com", "password": temp})
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Pending password change: /me works, everything else is blocked.
    assert client.get(f"{API}/me", headers=headers).status_code == 200
    blocked = client.get(f"{API}/org", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"

    changed = client.post(
        f"{API}/auth/change-password",
        headers=headers,
        json={"current_password": temp, "new_password": "MyOwnPass9"},
    )
    assert changed.status_code == 200
    new_headers = {"Authorization": f"Bearer {changed.json()['access_token']}"}
    assert client.get(f"{API}/org", headers=new_headers).status_code == 200


def test_cannot_create_contractor_role_directly(client: TestClient) -> None:
    owner = signup(client)
    r = client.post(
        f"{API}/users",
        headers=owner.headers,
        json={"email": "ct@example.com", "full_name": "CT", "role": "contractor"},
    )
    assert r.status_code == 422


def test_non_admin_cannot_manage_users(client: TestClient, db: Session) -> None:
    owner = signup(client)
    for role in (Role.SITE_MANAGER, Role.VIEWER):
        actor = make_user(db, owner.org_id, role)
        assert client.get(f"{API}/users", headers=actor.headers).status_code == 403
        r = client.post(
            f"{API}/users",
            headers=actor.headers,
            json={"email": "x@example.com", "full_name": "X", "role": "viewer"},
        )
        assert r.status_code == 403


def test_list_users_filters(client: TestClient, db: Session) -> None:
    owner = signup(client)
    make_user(db, owner.org_id, Role.SITE_MANAGER)
    make_user(db, owner.org_id, Role.VIEWER)
    r = client.get(f"{API}/users", headers=owner.headers, params={"role": "site_manager"})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["role"] == "site_manager"


def test_last_admin_and_self_protection(client: TestClient) -> None:
    owner = signup(client)
    self_deactivate = client.patch(
        f"{API}/users/{owner.user_id}", headers=owner.headers, json={"is_active": False}
    )
    assert self_deactivate.status_code == 400
    assert self_deactivate.json()["error"]["code"] == "SELF_CHANGE"


def test_deactivated_user_cannot_use_token_or_login(client: TestClient, db: Session) -> None:
    owner = signup(client)
    sm = make_user(db, owner.org_id, Role.SITE_MANAGER)
    r = client.patch(f"{API}/users/{sm.user_id}", headers=owner.headers, json={"is_active": False})
    assert r.status_code == 200
    assert client.get(f"{API}/me", headers=sm.headers).status_code == 401
    login = client.post(f"{API}/auth/login", json={"email": sm.email, "password": "Passw0rd123"})
    assert login.status_code == 401


def test_role_change_is_effective_immediately(client: TestClient, db: Session) -> None:
    owner = signup(client)
    sm = make_user(db, owner.org_id, Role.SITE_MANAGER)
    r = client.patch(f"{API}/users/{sm.user_id}", headers=owner.headers, json={"role": "org_admin"})
    assert r.status_code == 200
    # Same token, new role read from DB.
    assert client.get(f"{API}/users", headers=sm.headers).status_code == 200


def test_reset_password(client: TestClient, db: Session) -> None:
    owner = signup(client)
    sm = make_user(db, owner.org_id, Role.SITE_MANAGER)
    r = client.post(f"{API}/users/{sm.user_id}/reset-password", headers=owner.headers)
    assert r.status_code == 200
    temp = r.json()["temp_password"]
    login = client.post(f"{API}/auth/login", json={"email": sm.email, "password": temp})
    assert login.status_code == 200
    assert login.json()["user"]["must_change_password"] is True
