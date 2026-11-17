import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.common.enums import ActiveStatus, ContractStatus, Role
from app.core.db import get_db
from app.core.pagination import Page, PageParams, page_params
from app.modules.auth.deps import CurrentUser, require_org_user, require_roles
from app.modules.contractors import service
from app.modules.contractors.schemas import (
    ContractCreate,
    ContractorCreate,
    ContractorLoginCreate,
    ContractorOut,
    ContractorUpdate,
    ContractOut,
    ContractUpdate,
    PaymentCreate,
    PaymentOut,
)
from app.modules.users.schemas import UserOut, UserWithTempPassword

router = APIRouter(tags=["contractors"])

admin_only = require_roles(Role.ORG_ADMIN)
managers = require_roles(Role.ORG_ADMIN, Role.SITE_MANAGER)


# ---- contractors ------------------------------------------------------------
@router.get("/contractors", response_model=Page[ContractorOut])
def list_contractors(
    status: ActiveStatus | None = Query(None),
    q: str | None = Query(None, max_length=100),
    params: PageParams = Depends(page_params),
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> Page[ContractorOut]:
    items, total = service.list_contractors(db, user, params, status=status, q=q)
    return Page[ContractorOut](
        items=items, total=total, page=params.page, page_size=params.page_size
    )


@router.post("/contractors", response_model=ContractorOut, status_code=201)
def create_contractor(
    data: ContractorCreate, user: CurrentUser = Depends(managers), db: Session = Depends(get_db)
) -> ContractorOut:
    return service.create_contractor(db, user, data)


@router.get("/contractors/{contractor_id}", response_model=ContractorOut)
def get_contractor(
    contractor_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> ContractorOut:
    return service.get_contractor(db, user, contractor_id)


@router.patch("/contractors/{contractor_id}", response_model=ContractorOut)
def update_contractor(
    contractor_id: uuid.UUID,
    data: ContractorUpdate,
    user: CurrentUser = Depends(managers),
    db: Session = Depends(get_db),
) -> ContractorOut:
    return service.update_contractor(db, user, contractor_id, data)


@router.delete("/contractors/{contractor_id}", status_code=204)
def archive_contractor(
    contractor_id: uuid.UUID, user: CurrentUser = Depends(managers), db: Session = Depends(get_db)
) -> Response:
    service.archive_contractor(db, user, contractor_id)
    return Response(status_code=204)


@router.post(
    "/contractors/{contractor_id}/login", response_model=UserWithTempPassword, status_code=201
)
def create_contractor_login(
    contractor_id: uuid.UUID,
    data: ContractorLoginCreate,
    user: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> UserWithTempPassword:
    login, temp = service.create_contractor_login(
        db, user, contractor_id, str(data.email), data.full_name
    )
    return UserWithTempPassword(user=UserOut.model_validate(login), temp_password=temp)


# ---- contracts --------------------------------------------------------------
@router.get("/contracts", response_model=Page[ContractOut])
def list_contracts(
    project_id: uuid.UUID | None = Query(None),
    contractor_id: uuid.UUID | None = Query(None),
    status: ContractStatus | None = Query(None),
    params: PageParams = Depends(page_params),
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> Page[ContractOut]:
    items, total = service.list_contracts(
        db, user, params, project_id=project_id, contractor_id=contractor_id, status=status
    )
    return Page[ContractOut](items=items, total=total, page=params.page, page_size=params.page_size)


@router.post("/contracts", response_model=ContractOut, status_code=201)
def create_contract(
    data: ContractCreate, user: CurrentUser = Depends(managers), db: Session = Depends(get_db)
) -> ContractOut:
    return service.create_contract(db, user, data)


@router.get("/contracts/{contract_id}", response_model=ContractOut)
def get_contract(
    contract_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> ContractOut:
    return service.get_contract(db, user, contract_id)


@router.patch("/contracts/{contract_id}", response_model=ContractOut)
def update_contract(
    contract_id: uuid.UUID,
    data: ContractUpdate,
    user: CurrentUser = Depends(managers),
    db: Session = Depends(get_db),
) -> ContractOut:
    return service.update_contract(db, user, contract_id, data)


@router.delete("/contracts/{contract_id}", status_code=204)
def archive_contract(
    contract_id: uuid.UUID, user: CurrentUser = Depends(managers), db: Session = Depends(get_db)
) -> Response:
    service.archive_contract(db, user, contract_id)
    return Response(status_code=204)


# ---- payments ---------------------------------------------------------------
@router.get("/contracts/{contract_id}/payments", response_model=list[PaymentOut])
def list_payments(
    contract_id: uuid.UUID,
    user: CurrentUser = Depends(require_org_user),
    db: Session = Depends(get_db),
) -> list[PaymentOut]:
    return [PaymentOut.model_validate(p) for p in service.list_payments(db, user, contract_id)]


@router.post("/contracts/{contract_id}/payments", response_model=PaymentOut, status_code=201)
def create_payment(
    contract_id: uuid.UUID,
    data: PaymentCreate,
    user: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> PaymentOut:
    return PaymentOut.model_validate(service.create_payment(db, user, contract_id, data))


@router.delete("/contractor-payments/{payment_id}", status_code=204)
def archive_payment(
    payment_id: uuid.UUID, user: CurrentUser = Depends(admin_only), db: Session = Depends(get_db)
) -> Response:
    service.archive_payment(db, user, payment_id)
    return Response(status_code=204)
