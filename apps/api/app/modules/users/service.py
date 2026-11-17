import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common.audit import record_audit
from app.common.enums import Role
from app.core.errors import Conflict, DomainError, NotFound
from app.core.pagination import PageParams, paginate
from app.core.security import generate_temp_password, hash_password
from app.modules.auth.service import revoke_all_user_tokens
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate, UserUpdate


def email_taken(db: Session, email: str) -> bool:
    return (db.scalar(select(func.count()).select_from(User).where(User.email == email)) or 0) > 0


def _org_user(db: Session, org_id: uuid.UUID, user_id: uuid.UUID) -> User:
    user = db.scalar(
        select(User).where(
            User.id == user_id, User.organization_id == org_id, User.archived_at.is_(None)
        )
    )
    if user is None:
        raise NotFound("User not found")
    return user


def get_user(db: Session, org_id: uuid.UUID, user_id: uuid.UUID) -> User:
    return _org_user(db, org_id, user_id)


def list_users(
    db: Session,
    org_id: uuid.UUID,
    params: PageParams,
    *,
    role: Role | None = None,
    is_active: bool | None = None,
    q: str | None = None,
) -> tuple[list[User], int]:
    stmt = select(User).where(User.organization_id == org_id, User.archived_at.is_(None))
    if role is not None:
        stmt = stmt.where(User.role == role.value)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.full_name.ilike(like), User.email.ilike(like)))
    return paginate(db, stmt.order_by(User.full_name), params)


def create_org_user(
    db: Session,
    org_id: uuid.UUID,
    *,
    email: str,
    full_name: str,
    phone: str | None,
    role: Role,
    actor_id: uuid.UUID,
    contractor_id: uuid.UUID | None = None,
) -> tuple[User, str]:
    """Create a user with a temporary password they must change at first login (AUTH-04)."""
    if email_taken(db, email):
        raise Conflict("Email is already registered", code="EMAIL_TAKEN")
    temp = generate_temp_password()
    user = User(
        organization_id=org_id,
        email=email,
        full_name=full_name.strip(),
        phone=phone,
        role=role.value,
        contractor_id=contractor_id,
        password_hash=hash_password(temp),
        must_change_password=True,
        created_by=actor_id,
    )
    db.add(user)
    db.flush()
    return user, temp


def create_user(
    db: Session, org_id: uuid.UUID, data: UserCreate, actor_id: uuid.UUID
) -> tuple[User, str]:
    user, temp = create_org_user(
        db,
        org_id,
        email=str(data.email),
        full_name=data.full_name,
        phone=data.phone,
        role=Role(data.role),
        actor_id=actor_id,
    )
    db.commit()
    db.refresh(user)
    return user, temp


def _active_admin_count(db: Session, org_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(
                User.organization_id == org_id,
                User.role == Role.ORG_ADMIN.value,
                User.is_active.is_(True),
                User.archived_at.is_(None),
            )
        )
        or 0
    )


def update_user(
    db: Session, org_id: uuid.UUID, user_id: uuid.UUID, data: UserUpdate, actor_id: uuid.UUID
) -> User:
    user = _org_user(db, org_id, user_id)
    fields = data.model_dump(exclude_unset=True)

    new_role = fields.get("role")
    deactivating = fields.get("is_active") is False
    if user.role == Role.CONTRACTOR.value and new_role is not None:
        raise DomainError("Contractor logins cannot change role", code="ROLE_NOT_CHANGEABLE")
    if user.id == actor_id and (deactivating or (new_role and new_role != user.role)):
        raise DomainError(
            "You cannot deactivate or change the role of your own account", code="SELF_CHANGE"
        )
    losing_admin = user.role == Role.ORG_ADMIN.value and (
        deactivating or (new_role is not None and new_role != Role.ORG_ADMIN.value)
    )
    if losing_admin and _active_admin_count(db, org_id) <= 1:
        raise DomainError("Organization must keep at least one active admin", code="LAST_ADMIN")

    before = {"role": user.role, "is_active": user.is_active}
    if "full_name" in fields:
        user.full_name = fields["full_name"].strip()
    if "phone" in fields:
        user.phone = fields["phone"]
    if new_role is not None:
        user.role = new_role
    if "is_active" in fields:
        user.is_active = fields["is_active"]
        if not user.is_active:
            revoke_all_user_tokens(db, user.id)
    user.updated_by = actor_id

    after = {"role": user.role, "is_active": user.is_active}
    if before != after:
        record_audit(
            db,
            organization_id=org_id,
            actor_user_id=actor_id,
            entity_type="user",
            entity_id=user.id,
            action="role_change" if before["role"] != after["role"] else "status_change",
            before=before,
            after=after,
        )
    db.commit()
    db.refresh(user)
    return user


def reset_password(
    db: Session, org_id: uuid.UUID, user_id: uuid.UUID, actor_id: uuid.UUID
) -> tuple[User, str]:
    user = _org_user(db, org_id, user_id)
    temp = generate_temp_password()
    user.password_hash = hash_password(temp)
    user.must_change_password = True
    user.updated_by = actor_id
    revoke_all_user_tokens(db, user.id)
    record_audit(
        db,
        organization_id=org_id,
        actor_user_id=actor_id,
        entity_type="user",
        entity_id=user.id,
        action="password_reset",
    )
    db.commit()
    db.refresh(user)
    return user, temp
