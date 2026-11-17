import uuid
from decimal import Decimal

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.common.audit import record_audit
from app.common.enums import ActiveStatus, ContractStatus, Role
from app.common.repository import TenantRepository
from app.common.validators import raise_conflict_from
from app.core.errors import Conflict, DomainError, Forbidden, NotFound
from app.core.pagination import PageParams, paginate
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contract, Contractor, ContractorPayment
from app.modules.contractors.schemas import (
    ContractCreate,
    ContractorCreate,
    ContractorOut,
    ContractorUpdate,
    ContractOut,
    ContractUpdate,
    PaymentCreate,
)
from app.modules.projects.access import get_project, project_ids_for
from app.modules.projects.models import Project
from app.modules.users import service as users_service
from app.modules.users.models import User
from app.modules.workforce.models import Worker

_CONTRACTOR_CONFLICTS = {
    "uq_contractors_org_cnic": ("CNIC_TAKEN", "A contractor with this CNIC already exists")
}


class ContractorRepository(TenantRepository[Contractor]):
    model = Contractor
    not_found_message = "Contractor not found"


class ContractRepository(TenantRepository[Contract]):
    model = Contract
    not_found_message = "Contract not found"


class PaymentRepository(TenantRepository[ContractorPayment]):
    model = ContractorPayment
    not_found_message = "Payment not found"


# ---- contractors ------------------------------------------------------------
def _contractor_out(db: Session, c: Contractor) -> ContractorOut:
    out = ContractorOut.model_validate(c)
    login = db.scalar(select(User).where(User.contractor_id == c.id, User.archived_at.is_(None)))
    if login:
        out.login_user_id, out.login_email = login.id, login.email
    out.worker_count = (
        db.scalar(
            select(func.count())
            .select_from(Worker)
            .where(Worker.contractor_id == c.id, Worker.archived_at.is_(None))
        )
        or 0
    )
    return out


def _contractor_for(db: Session, user: CurrentUser, contractor_id: uuid.UUID) -> Contractor:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot access contractors")
    if user.role == Role.CONTRACTOR and contractor_id != user.contractor_id:
        raise NotFound("Contractor not found")
    return ContractorRepository(db, user.org_id).get_or_404(contractor_id)


def list_contractors(
    db: Session,
    user: CurrentUser,
    params: PageParams,
    *,
    status: ActiveStatus | None = None,
    q: str | None = None,
) -> tuple[list[ContractorOut], int]:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot access contractors")
    stmt = ContractorRepository(db, user.org_id).query()
    if user.role == Role.CONTRACTOR:
        stmt = stmt.where(Contractor.id == user.contractor_id)
    if status:
        stmt = stmt.where(Contractor.status == status.value)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Contractor.name.ilike(like),
                Contractor.company_name.ilike(like),
                Contractor.cnic.ilike(like),
                Contractor.phone.ilike(like),
            )
        )
    rows, total = paginate(db, stmt.order_by(Contractor.name), params)
    return [_contractor_out(db, c) for c in rows], total


def get_contractor(db: Session, user: CurrentUser, contractor_id: uuid.UUID) -> ContractorOut:
    return _contractor_out(db, _contractor_for(db, user, contractor_id))


def create_contractor(db: Session, user: CurrentUser, data: ContractorCreate) -> ContractorOut:
    c = Contractor(**data.model_dump(mode="python"))
    try:
        ContractorRepository(db, user.org_id).add(c, actor_id=user.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _CONTRACTOR_CONFLICTS)
    db.refresh(c)
    return _contractor_out(db, c)


def update_contractor(
    db: Session, user: CurrentUser, contractor_id: uuid.UUID, data: ContractorUpdate
) -> ContractorOut:
    c = _contractor_for(db, user, contractor_id)
    for k, v in data.model_dump(exclude_unset=True, mode="python").items():
        if v is None and k in {"type", "name", "status"}:
            continue
        setattr(c, k, v)
    if c.type == "firm" and not c.company_name:
        raise DomainError("company_name is required for a firm", code="COMPANY_NAME_REQUIRED")
    c.updated_by = user.id
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _CONTRACTOR_CONFLICTS)
    db.refresh(c)
    return _contractor_out(db, c)


def archive_contractor(db: Session, user: CurrentUser, contractor_id: uuid.UUID) -> None:
    c = _contractor_for(db, user, contractor_id)
    active = db.scalar(
        select(func.count())
        .select_from(Contract)
        .where(
            Contract.contractor_id == c.id,
            Contract.status == ContractStatus.ACTIVE.value,
            Contract.archived_at.is_(None),
        )
    )
    if active:
        raise Conflict("Contractor has active contracts", code="CONTRACTOR_HAS_ACTIVE_CONTRACTS")
    ContractorRepository(db, user.org_id).archive(c, actor_id=user.id)
    login = db.scalar(select(User).where(User.contractor_id == c.id))
    if login is not None:
        login.is_active = False
    db.commit()


def create_contractor_login(
    db: Session, user: CurrentUser, contractor_id: uuid.UUID, email: str, full_name: str | None
) -> tuple[User, str]:
    c = _contractor_for(db, user, contractor_id)
    if db.scalar(select(User.id).where(User.contractor_id == c.id)) is not None:
        raise Conflict("This contractor already has a login", code="CONTRACTOR_HAS_LOGIN")
    login, temp = users_service.create_org_user(
        db,
        user.org_id,
        email=email,
        full_name=full_name or c.name,
        phone=c.phone,
        role=Role.CONTRACTOR,
        actor_id=user.id,
        contractor_id=c.id,
    )
    db.commit()
    db.refresh(login)
    return login, temp


# ---- contracts --------------------------------------------------------------
def _paid_subquery() -> Select[uuid.UUID, Decimal]:
    return (
        select(
            ContractorPayment.contract_id,
            func.coalesce(func.sum(ContractorPayment.amount), 0).label("paid"),
        )
        .where(ContractorPayment.archived_at.is_(None))
        .group_by(ContractorPayment.contract_id)
    )


def _contract_rows(db: Session, stmt: Select) -> list[ContractOut]:
    paid = _paid_subquery().subquery()
    rows = db.execute(
        stmt.add_columns(Contractor.name, Project.name, Project.code, func.coalesce(paid.c.paid, 0))
        .join(Contractor, Contractor.id == Contract.contractor_id)
        .join(Project, Project.id == Contract.project_id)
        .outerjoin(paid, paid.c.contract_id == Contract.id)
    ).all()
    out = []
    for c, contractor_name, project_name, project_code, paid_amount in rows:
        paid_dec = Decimal(paid_amount)
        out.append(
            ContractOut(
                id=c.id,
                contractor_id=c.contractor_id,
                contractor_name=contractor_name,
                project_id=c.project_id,
                project_name=project_name,
                project_code=project_code,
                title=c.title,
                scope=c.scope,
                agreed_amount=c.agreed_amount,
                paid_amount=paid_dec,
                balance=c.agreed_amount - paid_dec,
                start_date=c.start_date,
                end_date=c.end_date,
                status=c.status,
                created_at=c.created_at,
            )
        )
    return out


def _scoped_contracts(db: Session, user: CurrentUser) -> Select:
    if user.role == Role.VIEWER:
        raise Forbidden("Viewers cannot access contracts")
    stmt = ContractRepository(db, user.org_id).query()
    if user.role == Role.CONTRACTOR:
        stmt = stmt.where(Contract.contractor_id == user.contractor_id)
    else:
        ids = project_ids_for(db, user)
        if ids is not None:
            stmt = stmt.where(Contract.project_id.in_(ids))
    return stmt


def list_contracts(
    db: Session,
    user: CurrentUser,
    params: PageParams,
    *,
    project_id: uuid.UUID | None = None,
    contractor_id: uuid.UUID | None = None,
    status: ContractStatus | None = None,
) -> tuple[list[ContractOut], int]:
    stmt = _scoped_contracts(db, user)
    if project_id:
        stmt = stmt.where(Contract.project_id == project_id)
    if contractor_id:
        stmt = stmt.where(Contract.contractor_id == contractor_id)
    if status:
        stmt = stmt.where(Contract.status == status.value)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    page = stmt.order_by(Contract.created_at.desc()).offset(params.offset).limit(params.page_size)
    return _contract_rows(db, page), total


def get_contract(db: Session, user: CurrentUser, contract_id: uuid.UUID) -> ContractOut:
    rows = _contract_rows(db, _scoped_contracts(db, user).where(Contract.id == contract_id))
    if not rows:
        raise NotFound("Contract not found")
    return rows[0]


def _contract_for_write(db: Session, user: CurrentUser, contract_id: uuid.UUID) -> Contract:
    c = ContractRepository(db, user.org_id).get_or_404(contract_id)
    get_project(db, user, c.project_id, write=True)
    return c


def create_contract(db: Session, user: CurrentUser, data: ContractCreate) -> ContractOut:
    get_project(db, user, data.project_id, write=True)
    contractor = ContractorRepository(db, user.org_id).get_or_404(data.contractor_id)
    if contractor.status != ActiveStatus.ACTIVE.value:
        raise DomainError("Contractor is inactive", code="CONTRACTOR_INACTIVE")
    c = Contract(**data.model_dump(mode="python"))
    ContractRepository(db, user.org_id).add(c, actor_id=user.id)
    db.commit()
    return get_contract(db, user, c.id)


def update_contract(
    db: Session, user: CurrentUser, contract_id: uuid.UUID, data: ContractUpdate
) -> ContractOut:
    c = _contract_for_write(db, user, contract_id)
    before = {"status": c.status, "agreed_amount": str(c.agreed_amount)}
    for k, v in data.model_dump(exclude_unset=True, mode="python").items():
        if v is None and k in {"title", "agreed_amount", "status"}:
            continue
        setattr(c, k, v)
    if c.start_date and c.end_date and c.end_date < c.start_date:
        raise DomainError("End date must be on or after the start date", code="INVALID_DATES")
    c.updated_by = user.id
    after = {"status": c.status, "agreed_amount": str(c.agreed_amount)}
    if before != after:
        record_audit(
            db,
            organization_id=user.org_id,
            actor_user_id=user.id,
            entity_type="contract",
            entity_id=c.id,
            action="update",
            before=before,
            after=after,
        )
    db.commit()
    return get_contract(db, user, c.id)


def archive_contract(db: Session, user: CurrentUser, contract_id: uuid.UUID) -> None:
    c = _contract_for_write(db, user, contract_id)
    has_payments = db.scalar(
        select(func.count())
        .select_from(ContractorPayment)
        .where(ContractorPayment.contract_id == c.id, ContractorPayment.archived_at.is_(None))
    )
    if has_payments:
        raise Conflict("Contract has payments; cancel it instead", code="CONTRACT_HAS_PAYMENTS")
    ContractRepository(db, user.org_id).archive(c, actor_id=user.id)
    db.commit()


# ---- payments (OA records; scoped readers view) ------------------------------
def list_payments(
    db: Session, user: CurrentUser, contract_id: uuid.UUID
) -> list[ContractorPayment]:
    get_contract(db, user, contract_id)  # scope check
    return list(
        db.scalars(
            PaymentRepository(db, user.org_id)
            .query()
            .where(ContractorPayment.contract_id == contract_id)
            .order_by(ContractorPayment.paid_on.desc(), ContractorPayment.created_at.desc())
        )
    )


def create_payment(
    db: Session, user: CurrentUser, contract_id: uuid.UUID, data: PaymentCreate
) -> ContractorPayment:
    contract = ContractRepository(db, user.org_id).get_or_404(contract_id)
    if contract.status == ContractStatus.CANCELLED.value:
        raise DomainError(
            "Cannot record a payment on a cancelled contract", code="CONTRACT_CANCELLED"
        )
    p = ContractorPayment(contract_id=contract_id, **data.model_dump(mode="python"))
    PaymentRepository(db, user.org_id).add(p, actor_id=user.id)
    record_audit(
        db,
        organization_id=user.org_id,
        actor_user_id=user.id,
        entity_type="contractor_payment",
        entity_id=p.id,
        action="create",
        after={"contract_id": str(contract_id), "amount": str(p.amount), "paid_on": str(p.paid_on)},
    )
    db.commit()
    db.refresh(p)
    return p


def archive_payment(db: Session, user: CurrentUser, payment_id: uuid.UUID) -> None:
    repo = PaymentRepository(db, user.org_id)
    p = repo.get_or_404(payment_id)
    repo.archive(p, actor_id=user.id)
    record_audit(
        db,
        organization_id=user.org_id,
        actor_user_id=user.id,
        entity_type="contractor_payment",
        entity_id=p.id,
        action="archive",
        before={"amount": str(p.amount), "paid_on": str(p.paid_on)},
    )
    db.commit()
