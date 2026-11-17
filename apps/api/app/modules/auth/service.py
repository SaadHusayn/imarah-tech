"""Sign-up, login, refresh-token rotation, logout, password change.

Imports only models from other modules (no other module service imports this one's
callers), so users.service may depend on it without cycles.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.core.config import get_settings
from app.core.errors import Conflict, DomainError, Unauthorized
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    password_needs_rehash,
    verify_password,
)
from app.modules.auth.models import RefreshToken
from app.modules.orgs.models import Organization
from app.modules.orgs.schemas import OrgSettings
from app.modules.users.models import User


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    expires_in: int
    refresh_token: str


@dataclass(frozen=True)
class ClientInfo:
    user_agent: str | None = None
    ip: str | None = None


def _now() -> datetime:
    return datetime.now(UTC)


def _issue(
    db: Session, user: User, client: ClientInfo, family_id: uuid.UUID | None = None
) -> tuple[IssuedTokens, RefreshToken]:
    settings = get_settings()
    access, expires_in = create_access_token(
        user_id=user.id,
        organization_id=user.organization_id,
        role=user.role,
        must_change_password=user.must_change_password,
    )
    raw = new_refresh_token()
    row = RefreshToken(
        user_id=user.id,
        family_id=family_id or uuid.uuid4(),
        token_hash=hash_token(raw),
        expires_at=_now() + timedelta(days=settings.refresh_token_ttl_days),
        user_agent=(client.user_agent or "")[:300] or None,
        ip=client.ip,
    )
    db.add(row)
    db.flush()
    return IssuedTokens(access, expires_in, raw), row


def revoke_all_user_tokens(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def _revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def signup(
    db: Session, *, full_name: str, email: str, password: str, company_name: str, client: ClientInfo
) -> tuple[User, IssuedTokens]:
    """AUTH-01: create an organization and its first Org Admin."""
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise Conflict("Email is already registered", code="EMAIL_TAKEN")
    org = Organization(name=company_name.strip(), settings=OrgSettings().to_db())
    db.add(org)
    db.flush()
    user = User(
        organization_id=org.id,
        email=email,
        full_name=full_name.strip(),
        role=Role.ORG_ADMIN.value,
        password_hash=hash_password(password),
        must_change_password=False,  # chose their own password
        last_login_at=_now(),
    )
    db.add(user)
    db.flush()
    org.created_by = user.id
    user.created_by = user.id
    tokens, _ = _issue(db, user, client)
    db.commit()
    db.refresh(user)
    return user, tokens


def login(
    db: Session, *, email: str, password: str, client: ClientInfo
) -> tuple[User, IssuedTokens]:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        verify_password(DUMMY_PASSWORD_HASH, password)  # equalise timing
        raise Unauthorized("Invalid email or password", code="INVALID_CREDENTIALS")
    if not verify_password(user.password_hash, password) or not user.can_login:
        raise Unauthorized("Invalid email or password", code="INVALID_CREDENTIALS")
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = _now()
    tokens, _ = _issue(db, user, client)
    db.commit()
    db.refresh(user)
    return user, tokens


def refresh(db: Session, *, raw_token: str | None, client: ClientInfo) -> tuple[User, IssuedTokens]:
    """Rotate a refresh token. Reuse of a revoked token revokes the whole family."""
    if not raw_token:
        raise Unauthorized("Missing refresh token", code="REFRESH_INVALID")
    row = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(raw_token))
        .with_for_update()
    )
    if row is None:
        raise Unauthorized("Invalid refresh token", code="REFRESH_INVALID")
    if row.revoked_at is not None:
        _revoke_family(db, row.family_id)
        db.commit()
        raise Unauthorized("Refresh token reuse detected", code="REFRESH_REUSED")
    if row.expires_at <= _now():
        raise Unauthorized("Refresh token expired", code="REFRESH_EXPIRED")
    user = db.get(User, row.user_id)
    if user is None or not user.can_login:
        _revoke_family(db, row.family_id)
        db.commit()
        raise Unauthorized("Account is not active", code="ACCOUNT_INACTIVE")

    tokens, new_row = _issue(db, user, client, family_id=row.family_id)
    row.revoked_at = _now()
    row.replaced_by = new_row.id
    db.commit()
    return user, tokens


def logout(db: Session, *, raw_token: str | None) -> None:
    if not raw_token:
        return
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token)))
    if row is not None:
        _revoke_family(db, row.family_id)
        db.commit()


def change_password(
    db: Session, *, user_id: uuid.UUID, current_password: str, new_password: str, client: ClientInfo
) -> tuple[User, IssuedTokens]:
    """Clears must_change_password. Revokes every session, then issues a fresh pair."""
    user = db.get(User, user_id)
    if user is None or not user.can_login:
        raise Unauthorized("Account is not active", code="ACCOUNT_INACTIVE")
    if not verify_password(user.password_hash, current_password):
        raise DomainError("Current password is incorrect", code="WRONG_PASSWORD")
    if current_password == new_password:
        raise DomainError("New password must differ from the current one", code="PASSWORD_REUSED")
    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    user.updated_by = user.id
    revoke_all_user_tokens(db, user.id)
    tokens, _ = _issue(db, user, client)
    db.commit()
    db.refresh(user)
    return user, tokens
