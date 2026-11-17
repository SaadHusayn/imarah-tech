"""Shared helpers for API tests."""

import uuid
from dataclasses import dataclass

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.core.security import create_access_token, hash_password
from app.modules.users.models import User

API = "/api/v1"
DEFAULT_PASSWORD = "Passw0rd123"


@dataclass
class Actor:
    user_id: uuid.UUID
    org_id: uuid.UUID
    role: Role
    email: str
    token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


def signup(
    client: TestClient, *, email: str | None = None, company: str = "Acme Builders"
) -> Actor:
    email = email or f"owner-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        f"{API}/auth/signup",
        json={
            "full_name": "Owner Person",
            "email": email,
            "password": DEFAULT_PASSWORD,
            "company_name": company,
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    return Actor(
        user_id=uuid.UUID(body["user"]["id"]),
        org_id=uuid.UUID(body["user"]["organization"]["id"]),
        role=Role.ORG_ADMIN,
        email=email,
        token=body["access_token"],
    )


def make_user(
    db: Session,
    org_id: uuid.UUID,
    role: Role,
    *,
    email: str | None = None,
    must_change_password: bool = False,
    contractor_id: uuid.UUID | None = None,
) -> Actor:
    """Insert a user directly and mint an access token for it."""
    email = email or f"{role.value}-{uuid.uuid4().hex[:8]}@example.com"
    user = User(
        organization_id=org_id,
        email=email,
        full_name=f"{role.value.title()} User",
        role=role.value,
        password_hash=hash_password(DEFAULT_PASSWORD),
        must_change_password=must_change_password,
        contractor_id=contractor_id,
    )
    db.add(user)
    db.flush()
    token, _ = create_access_token(
        user_id=user.id,
        organization_id=org_id,
        role=role.value,
        must_change_password=must_change_password,
    )
    return Actor(user_id=user.id, org_id=org_id, role=role, email=email, token=token)


# ---- Phase 1 builders (go through the API so permissions are exercised) -----
_counter = {"n": 0}


def _next() -> int:
    _counter["n"] += 1
    return _counter["n"]


def create_project(client: TestClient, actor: Actor, **overrides: object) -> dict:  # type: ignore[type-arg]
    n = _next()
    body = {
        "code": f"P-{n:03d}",
        "name": f"Project {n}",
        "start_date": "2026-01-01",
        "expected_end_date": "2027-12-31",
        "budget": "1000000.00",
        "status": "active",
    } | overrides
    r = client.post(f"{API}/projects", headers=actor.headers, json=body)
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


def add_members(client: TestClient, admin: Actor, project_id: str, *user_ids: uuid.UUID) -> None:
    r = client.put(
        f"{API}/projects/{project_id}/members",
        headers=admin.headers,
        json={"user_ids": [str(u) for u in user_ids]},
    )
    assert r.status_code == 200, r.text


def create_contractor(client: TestClient, actor: Actor, **overrides: object) -> dict:  # type: ignore[type-arg]
    n = _next()
    body = {"type": "individual", "name": f"Thekedar {n}", "phone": "0300-1234567"} | overrides
    r = client.post(f"{API}/contractors", headers=actor.headers, json=body)
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


def create_contract(
    client: TestClient, actor: Actor, contractor_id: str, project_id: str, **overrides: object
) -> dict:  # type: ignore[type-arg]
    body = {
        "contractor_id": contractor_id,
        "project_id": project_id,
        "title": "Brickwork Block A",
        "agreed_amount": "500000.00",
        "status": "active",
    } | overrides
    r = client.post(f"{API}/contracts", headers=actor.headers, json=body)
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


def cnic(n: int) -> str:
    return f"42101-{n:07d}-1"


def create_worker(client: TestClient, actor: Actor, **overrides: object) -> dict:  # type: ignore[type-arg]
    n = _next()
    body = {
        "full_name": f"Worker {n}",
        "cnic": cnic(n),
        "trade": "mason",
        "skill_level": "skilled",
        "join_date": "2026-01-01",
        "wage_type": "daily",
        "rate": "2500.00",
    } | overrides
    r = client.post(f"{API}/workers", headers=actor.headers, json=body)
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


def contractor_actor(client: TestClient, admin: Actor, contractor_id: str) -> Actor:
    """Create a login for a contractor and return an authenticated actor (password changed)."""
    email = f"ct-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        f"{API}/contractors/{contractor_id}/login", headers=admin.headers, json={"email": email}
    )
    assert r.status_code == 201, r.text
    temp = r.json()["temp_password"]
    login = client.post(f"{API}/auth/login", json={"email": email, "password": temp}).json()
    changed = client.post(
        f"{API}/auth/change-password",
        headers={"Authorization": f"Bearer {login['access_token']}"},
        json={"current_password": temp, "new_password": DEFAULT_PASSWORD},
    ).json()
    return Actor(
        user_id=uuid.UUID(changed["user"]["id"]),
        org_id=admin.org_id,
        role=Role.CONTRACTOR,
        email=email,
        token=changed["access_token"],
    )
