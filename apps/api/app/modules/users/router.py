import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.core.db import get_db
from app.core.pagination import Page, PageParams, page_params
from app.modules.auth.deps import CurrentUser, require_roles
from app.modules.users import service
from app.modules.users.schemas import UserCreate, UserOut, UserUpdate, UserWithTempPassword

router = APIRouter(prefix="/users", tags=["users"])

admin_only = require_roles(Role.ORG_ADMIN)


@router.get("", response_model=Page[UserOut])
def list_users(
    role: Role | None = Query(None),
    is_active: bool | None = Query(None),
    q: str | None = Query(None, max_length=100),
    params: PageParams = Depends(page_params),
    user: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Page[UserOut]:
    rows, total = service.list_users(db, user.org_id, params, role=role, is_active=is_active, q=q)
    return Page[UserOut](
        items=[UserOut.model_validate(r) for r in rows],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("", response_model=UserWithTempPassword, status_code=201)
def create_user(
    data: UserCreate,
    user: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> UserWithTempPassword:
    created, temp = service.create_user(db, user.org_id, data, user.id)
    return UserWithTempPassword(user=UserOut.model_validate(created), temp_password=temp)


@router.get("/{user_id}", response_model=UserOut)
def get_user(
    user_id: uuid.UUID,
    user: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> UserOut:
    return UserOut.model_validate(service.get_user(db, user.org_id, user_id))


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    data: UserUpdate,
    user: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> UserOut:
    return UserOut.model_validate(service.update_user(db, user.org_id, user_id, data, user.id))


@router.post("/{user_id}/reset-password", response_model=UserWithTempPassword)
def reset_password(
    user_id: uuid.UUID,
    user: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> UserWithTempPassword:
    target, temp = service.reset_password(db, user.org_id, user_id, user.id)
    return UserWithTempPassword(user=UserOut.model_validate(target), temp_password=temp)
