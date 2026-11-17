"""Authentication / authorization dependencies.

- get_current_user_allow_pending: any valid, active user (even with a pending password change)
- get_current_user: as above, but blocks users who must change their password
- require_roles(...): role gate
- require_org_user: any org user (excludes super admin)

Project-scope checks (require_project_access) are added with the projects module (Phase 1).
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.core.db import get_db
from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.modules.users.models import User

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID
    organization_id: uuid.UUID | None
    role: Role
    email: str
    full_name: str
    contractor_id: uuid.UUID | None
    must_change_password: bool

    @property
    def org_id(self) -> uuid.UUID:
        """Organization of an org user. Super admin has none and is refused here."""
        if self.organization_id is None:
            raise Forbidden("This action requires an organization user")
        return self.organization_id

    @property
    def is_org_admin(self) -> bool:
        return self.role == Role.ORG_ADMIN


def get_current_user_allow_pending(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if creds is None or creds.scheme.lower() != "bearer":
        raise Unauthorized("Not authenticated")
    claims = decode_access_token(creds.credentials)
    user = db.get(User, claims.user_id)
    if user is None or not user.can_login:
        raise Unauthorized("Account is not active", code="ACCOUNT_INACTIVE")
    # Role and password state are read from the DB, not the token, so changes apply instantly.
    return CurrentUser(
        id=user.id,
        organization_id=user.organization_id,
        role=Role(user.role),
        email=user.email,
        full_name=user.full_name,
        contractor_id=user.contractor_id,
        must_change_password=user.must_change_password,
    )


def get_current_user(user: CurrentUser = Depends(get_current_user_allow_pending)) -> CurrentUser:
    if user.must_change_password:
        raise Forbidden(
            "You must change your password before continuing", code="PASSWORD_CHANGE_REQUIRED"
        )
    return user


def require_org_user(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    _ = user.org_id
    return user


def require_roles(*roles: Role) -> Callable[..., CurrentUser]:
    allowed = set(roles)

    def _dep(user: CurrentUser = Depends(require_org_user)) -> CurrentUser:
        if user.role not in allowed:
            raise Forbidden("You do not have permission to perform this action")
        return user

    return _dep
