import uuid

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.core.config import get_settings
from app.core.db import get_db
from app.core.ratelimit import client_ip, limiter
from app.core.storage import Storage, get_storage
from app.modules.auth import service
from app.modules.auth.deps import CurrentUser, get_current_user_allow_pending
from app.modules.auth.schemas import (
    ChangePasswordIn,
    LoginIn,
    MeOut,
    Preferences,
    SignupIn,
    TokenOut,
)
from app.modules.orgs.service import get_org, to_summary
from app.modules.projects.access import project_ids_for
from app.modules.users.models import User

router = APIRouter(tags=["auth"])


def _client(request: Request) -> service.ClientInfo:
    return service.ClientInfo(
        user_agent=request.headers.get("user-agent"),
        ip=request.client.host if request.client else None,
    )


def _set_refresh_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        key=s.refresh_cookie_name,
        value=token,
        max_age=s.refresh_token_ttl_days * 24 * 3600,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path=s.refresh_cookie_path,
    )


def _clear_refresh_cookie(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(
        key=s.refresh_cookie_name,
        path=s.refresh_cookie_path,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
    )


def _project_ids(db: Session, user: User) -> set[uuid.UUID]:
    if user.organization_id is None or user.role == Role.ORG_ADMIN.value:
        return set()  # org admin: all projects (see MeOut.project_ids)
    current = CurrentUser(
        id=user.id,
        organization_id=user.organization_id,
        role=Role(user.role),
        email=user.email,
        full_name=user.full_name,
        contractor_id=user.contractor_id,
        must_change_password=user.must_change_password,
    )
    return project_ids_for(db, current) or set()


def build_me(db: Session, storage: Storage, user: User) -> MeOut:
    org = (
        to_summary(db, storage, get_org(db, user.organization_id)) if user.organization_id else None
    )
    return MeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=Role(user.role),
        must_change_password=user.must_change_password,
        contractor_id=user.contractor_id,
        preferences=Preferences.model_validate(user.preferences or {}),
        organization=org,
        project_ids=sorted(_project_ids(db, user)),
    )


def _token_out(db: Session, storage: Storage, user: User, tokens: service.IssuedTokens) -> TokenOut:
    return TokenOut(
        access_token=tokens.access_token,
        expires_in=tokens.expires_in,
        user=build_me(db, storage, user),
    )


@router.post("/auth/signup", response_model=TokenOut, status_code=201)
def signup(
    data: SignupIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> TokenOut:
    limiter.check(f"signup:ip:{client_ip(request)}", 10, 3600)
    user, tokens = service.signup(
        db,
        full_name=data.full_name,
        email=str(data.email),
        password=data.password,
        company_name=data.company_name,
        client=_client(request),
    )
    _set_refresh_cookie(response, tokens.refresh_token)
    return _token_out(db, storage, user, tokens)


@router.post("/auth/login", response_model=TokenOut)
def login(
    data: LoginIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> TokenOut:
    # Brute-force guard: per address and per account (credential stuffing across IPs).
    limiter.check(f"login:ip:{client_ip(request)}", 30, 300)
    limiter.check(f"login:email:{str(data.email).lower()}", 10, 300)
    user, tokens = service.login(
        db, email=str(data.email), password=data.password, client=_client(request)
    )
    _set_refresh_cookie(response, tokens.refresh_token)
    return _token_out(db, storage, user, tokens)


@router.post("/auth/refresh", response_model=TokenOut)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> TokenOut:
    limiter.check(f"refresh:ip:{client_ip(request)}", 120, 300)
    raw = request.cookies.get(get_settings().refresh_cookie_name)
    # On failure the error handler builds the 401; the stale cookie is harmless (revoked)
    # and the web client clears its session.
    user, tokens = service.refresh(db, raw_token=raw, client=_client(request))
    _set_refresh_cookie(response, tokens.refresh_token)
    return _token_out(db, storage, user, tokens)


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    service.logout(db, raw_token=request.cookies.get(get_settings().refresh_cookie_name))
    response.status_code = 204
    _clear_refresh_cookie(response)
    return response


@router.post("/auth/change-password", response_model=TokenOut)
def change_password(
    data: ChangePasswordIn,
    request: Request,
    response: Response,
    current: CurrentUser = Depends(get_current_user_allow_pending),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> TokenOut:
    limiter.check(f"password:user:{current.id}", 10, 300)
    user, tokens = service.change_password(
        db,
        user_id=current.id,
        current_password=data.current_password,
        new_password=data.new_password,
        client=_client(request),
    )
    _set_refresh_cookie(response, tokens.refresh_token)
    return _token_out(db, storage, user, tokens)


@router.get("/me", response_model=MeOut, tags=["me"])
def me(
    current: CurrentUser = Depends(get_current_user_allow_pending),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> MeOut:
    user = db.get(User, current.id)
    assert user is not None
    return build_me(db, storage, user)


@router.patch("/me/preferences", response_model=MeOut, tags=["me"])
def update_preferences(
    data: Preferences,
    current: CurrentUser = Depends(get_current_user_allow_pending),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> MeOut:
    user = db.get(User, current.id)
    assert user is not None
    user.preferences = {**(user.preferences or {}), **data.model_dump()}
    db.commit()
    db.refresh(user)
    return build_me(db, storage, user)
