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
