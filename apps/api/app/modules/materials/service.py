"""Material catalog, suppliers, per-project stock ledger (MAT-01…07, BR-MAT-1).

Every movement is an immutable transaction. The cached balance row is locked
(SELECT … FOR UPDATE) while a movement is applied, and a CHECK constraint makes a
negative balance impossible even under concurrency.
"""

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from fastapi import UploadFile
from sqlalchemy import case, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.common.enums import FileKind, MaterialTxnType, Role
from app.common.repository import TenantRepository
from app.common.validators import raise_conflict_from
from app.core.errors import Conflict, DomainError, Forbidden, NotFound
from app.core.pagination import PageParams, paginate
from app.core.storage import Storage
from app.modules.auth.deps import CurrentUser
from app.modules.files.service import save_upload
from app.modules.materials.models import (
    Material,
    MaterialTransaction,
    ProjectMaterialPlan,
    ProjectMaterialStock,
    Supplier,
)
from app.modules.materials.schemas import (
    MaterialCreate,
    MaterialUpdate,
    PlanItem,
    StockRow,
    StockView,
    SupplierCreate,
    SupplierUpdate,
    TxnCreate,
    TxnOut,
)
from app.modules.orgs.service import org_today
from app.modules.projects.access import get_project
from app.modules.projects.models import Project, Task

ZERO = Decimal("0")
_MATERIAL_CONFLICTS = {
    "uq_materials_org_name_unit": (
        "MATERIAL_EXISTS",
        "A material with this name and unit already exists",
    )
}
_SIGN = {
    MaterialTxnType.RECEIVED.value: 1,
    MaterialTxnType.TRANSFER_IN.value: 1,
    MaterialTxnType.CONSUMED.value: -1,
    MaterialTxnType.RETURNED.value: -1,
    MaterialTxnType.TRANSFER_OUT.value: -1,
}
# Value flows that count toward project material cost (purchases in, returns/transfers out).
_COST_SIGN = {"received": 1, "transfer_in": 1, "returned": -1, "transfer_out": -1}


class MaterialRepository(TenantRepository[Material]):
    model = Material
    not_found_message = "Material not found"


class SupplierRepository(TenantRepository[Supplier]):
    model = Supplier
    not_found_message = "Supplier not found"


def _managers_only(user: CurrentUser) -> None:
    if user.role not in (Role.ORG_ADMIN, Role.SITE_MANAGER):
        raise Forbidden("Only admins and site managers manage materials")


# ---- catalog ------------------------------------------------------------------
def list_materials(db: Session, user: CurrentUser, q: str | None = None) -> list[Material]:
    stmt = MaterialRepository(db, user.org_id).query()
    if q:
        stmt = stmt.where(Material.name.ilike(f"%{q.strip()}%"))
    return list(db.scalars(stmt.order_by(Material.category, Material.name)))


def create_material(db: Session, user: CurrentUser, data: MaterialCreate) -> Material:
    _managers_only(user)
    fields = data.model_dump(mode="python")
    if fields.get("cv_units_per_item") is None:
        fields.pop("cv_units_per_item", None)  # column default 1
    m = Material(**fields)
    m.name = m.name.strip()
    try:
        MaterialRepository(db, user.org_id).add(m, actor_id=user.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _MATERIAL_CONFLICTS)
    db.refresh(m)
    return m


def update_material(
    db: Session, user: CurrentUser, material_id: uuid.UUID, data: MaterialUpdate
) -> Material:
    _managers_only(user)
    m = MaterialRepository(db, user.org_id).get_or_404(material_id)
    fields = data.model_dump(exclude_unset=True, mode="python")
    if "unit" in fields and fields["unit"] and fields["unit"] != m.unit:
        used = db.scalar(
            select(func.count())
            .select_from(MaterialTransaction)
            .where(MaterialTransaction.material_id == m.id)
        )
        if used:
            raise Conflict("Unit can't change once stock has moved", code="UNIT_LOCKED")
    for k, v in fields.items():
        if v is None and k in {"name", "category", "unit", "cv_units_per_item"}:
            continue
        setattr(m, k, v.strip() if k == "name" else v)
    m.updated_by = user.id
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_conflict_from(exc, _MATERIAL_CONFLICTS)
    db.refresh(m)
    return m


def archive_material(db: Session, user: CurrentUser, material_id: uuid.UUID) -> None:
    _managers_only(user)
    repo = MaterialRepository(db, user.org_id)
    m = repo.get_or_404(material_id)
    in_stock = db.scalar(
        select(func.count())
        .select_from(ProjectMaterialStock)
        .where(ProjectMaterialStock.material_id == m.id, ProjectMaterialStock.balance > 0)
    )
    if in_stock:
        raise Conflict("Material is still in stock on a project", code="MATERIAL_IN_STOCK")
    repo.archive(m, actor_id=user.id)
    db.commit()


# ---- suppliers ------------------------------------------------------------------
def list_suppliers(
    db: Session, user: CurrentUser, params: PageParams, q: str | None = None
) -> tuple[list[Supplier], int]:
    stmt = SupplierRepository(db, user.org_id).query()
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Supplier.name.ilike(like),
                Supplier.contact_person.ilike(like),
                Supplier.phone.ilike(like),
            )
        )
    return paginate(db, stmt.order_by(Supplier.name), params)


def create_supplier(db: Session, user: CurrentUser, data: SupplierCreate) -> Supplier:
    _managers_only(user)
    s = Supplier(**data.model_dump(mode="python"))
    s.name = s.name.strip()
    SupplierRepository(db, user.org_id).add(s, actor_id=user.id)
    db.commit()
    db.refresh(s)
    return s


def update_supplier(
    db: Session, user: CurrentUser, supplier_id: uuid.UUID, data: SupplierUpdate
) -> Supplier:
    _managers_only(user)
    s = SupplierRepository(db, user.org_id).get_or_404(supplier_id)
    for k, v in data.model_dump(exclude_unset=True, mode="python").items():
        if k == "name" and not v:
            continue
        setattr(s, k, v)
    s.updated_by = user.id
    db.commit()
    db.refresh(s)
    return s


def archive_supplier(db: Session, user: CurrentUser, supplier_id: uuid.UUID) -> None:
    _managers_only(user)
    repo = SupplierRepository(db, user.org_id)
    repo.archive(repo.get_or_404(supplier_id), actor_id=user.id)
    db.commit()


# ---- plans ------------------------------------------------------------------------
def set_plans(
    db: Session, user: CurrentUser, project_id: uuid.UUID, items: list[PlanItem]
) -> StockView:
    _managers_only(user)
    get_project(db, user, project_id, write=True)
    repo = MaterialRepository(db, user.org_id)
    for it in items:
        repo.get_or_404(it.material_id)
        existing = db.get(ProjectMaterialPlan, (project_id, it.material_id))
        if existing is None:
            db.add(
                ProjectMaterialPlan(
                    organization_id=user.org_id,
                    project_id=project_id,
                    material_id=it.material_id,
                    planned_qty=it.planned_qty,
                    reorder_level=it.reorder_level,
                    created_by=user.id,
                )
            )
        else:
            existing.planned_qty = it.planned_qty
            existing.reorder_level = it.reorder_level
            existing.updated_by = user.id
    db.commit()
    return stock_view(db, user, project_id)


# ---- stock view ---------------------------------------------------------------------
def _q3(v: Decimal) -> Decimal:
    return v.quantize(Decimal("0.001"))


def stock_view(db: Session, user: CurrentUser, project_id: uuid.UUID) -> StockView:
    project: Project = get_project(db, user, project_id)
    sums = {
        mid: (rec, con, cost, rec_qty_priced, rec_cost)
        for mid, rec, con, cost, rec_qty_priced, rec_cost in db.execute(
            select(
                MaterialTransaction.material_id,
                func.coalesce(
                    func.sum(
                        case(
                            (
                                MaterialTransaction.type.in_(["received", "transfer_in"]),
                                MaterialTransaction.quantity,
                            )
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case((MaterialTransaction.type == "consumed", MaterialTransaction.quantity))
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            *[
                                (MaterialTransaction.type == t, MaterialTransaction.total_cost * s)
                                for t, s in _COST_SIGN.items()
                            ],
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                MaterialTransaction.type.in_(["received", "transfer_in"])
                                & MaterialTransaction.unit_price.isnot(None),
                                MaterialTransaction.quantity,
                            )
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                MaterialTransaction.type.in_(["received", "transfer_in"]),
                                MaterialTransaction.total_cost,
                            )
                        )
                    ),
                    0,
                ),
            )
            .where(MaterialTransaction.project_id == project_id)
            .group_by(MaterialTransaction.material_id)
        )
    }
    balances = dict(
        db.execute(
            select(ProjectMaterialStock.material_id, ProjectMaterialStock.balance).where(
                ProjectMaterialStock.project_id == project_id
            )
        ).all()
    )
    plans = {
        p.material_id: p
        for p in db.scalars(
            select(ProjectMaterialPlan).where(ProjectMaterialPlan.project_id == project_id)
        )
    }
    ids = set(sums) | set(balances) | set(plans)
    materials = (
        {m.id: m for m in db.scalars(select(Material).where(Material.id.in_(ids)))} if ids else {}
    )

    rows: list[StockRow] = []
    for mid in ids:
        m = materials.get(mid)
        if m is None:
            continue
        rec, con, cost, priced_qty, priced_cost = sums.get(mid, (0, 0, 0, 0, 0))
        plan = plans.get(mid)
        planned = plan.planned_qty if plan else None
        reorder = plan.reorder_level if plan and plan.reorder_level is not None else m.reorder_level
        balance = Decimal(balances.get(mid, 0))
        con_d = Decimal(con)
        used_pct = (
            (con_d / planned * 100).quantize(Decimal("0.1"), ROUND_HALF_UP) if planned else None
        )
        rows.append(
            StockRow(
                material_id=mid,
                name=m.name,
                category=m.category,
                unit=m.unit,
                balance=_q3(balance),
                received_qty=_q3(Decimal(rec)),
                consumed_qty=_q3(con_d),
                planned_qty=planned,
                used_pct_of_plan=used_pct,
                over_plan=bool(planned is not None and con_d > planned),
                reorder_level=reorder,
                low_stock=bool(reorder is not None and balance < reorder),
                cost_to_date=Decimal(cost).quantize(Decimal("0.01")),
                avg_unit_cost=(Decimal(priced_cost) / Decimal(priced_qty)).quantize(Decimal("0.01"))
                if Decimal(priced_qty) > 0
                else None,
            )
        )
    rows.sort(key=lambda r: (not r.low_stock, r.category, r.name))
    total = sum((r.cost_to_date for r in rows), ZERO)
    return StockView(
        project_id=project_id,
        budget=project.budget,
        material_cost=total,
        cost_pct_of_budget=(total / project.budget * 100).quantize(Decimal("0.1"), ROUND_HALF_UP)
        if project.budget
        else None,
        low_stock_count=sum(1 for r in rows if r.low_stock),
        rows=rows,
    )


# ---- transactions -------------------------------------------------------------------
def _apply(
    db: Session, org_id: uuid.UUID, project_id: uuid.UUID, material_id: uuid.UUID, delta: Decimal
) -> Decimal:
    """Atomically change the cached balance. Raises STOCK_NEGATIVE if it would drop below 0."""
    db.execute(
        insert(ProjectMaterialStock)
        .values(organization_id=org_id, project_id=project_id, material_id=material_id, balance=0)
        .on_conflict_do_nothing()
    )
    row = db.scalar(
        select(ProjectMaterialStock)
        .where(
            ProjectMaterialStock.project_id == project_id,
            ProjectMaterialStock.material_id == material_id,
        )
        .with_for_update()
    )
    assert row is not None
    new = row.balance + delta
    if new < 0:
        raise Conflict(
            f"Only {_q3(row.balance)} in stock",
            code="STOCK_NEGATIVE",
            details={"available": str(_q3(row.balance))},
        )
    row.balance = new
    return new


def _avg_cost(db: Session, project_id: uuid.UUID, material_id: uuid.UUID) -> Decimal | None:
    qty, cost = db.execute(
        select(
            func.sum(MaterialTransaction.quantity), func.sum(MaterialTransaction.total_cost)
        ).where(
            MaterialTransaction.project_id == project_id,
            MaterialTransaction.material_id == material_id,
            MaterialTransaction.type.in_(["received", "transfer_in"]),
            MaterialTransaction.unit_price.isnot(None),
        )
    ).one()
    if not qty:
        return None
    return (Decimal(cost or 0) / Decimal(qty)).quantize(Decimal("0.01"))


def create_transaction(
    db: Session, user: CurrentUser, project_id: uuid.UUID, data: TxnCreate, *, commit: bool = True
) -> list[TxnOut]:
    """``commit=False``: flush only, the caller commits (e.g. confirming a camera suggestion)."""
    _managers_only(user)
    project = get_project(db, user, project_id, write=True)
    material = MaterialRepository(db, user.org_id).get_or_404(data.material_id)
    if data.txn_date > org_today(db, user.org_id):
        raise DomainError("Date cannot be in the future", code="FUTURE_DATE")
    if data.txn_date < project.start_date:
        raise DomainError("Date is before the project start", code="BEFORE_PROJECT_START")
    if data.supplier_id is not None:
        SupplierRepository(db, user.org_id).get_or_404(data.supplier_id)
    if data.task_id is not None:
        task = db.get(Task, data.task_id)
        if task is None or task.project_id != project_id or task.archived_at is not None:
            raise DomainError("Task does not belong to this project", code="TASK_PROJECT_MISMATCH")

    common = {
        "organization_id": user.org_id,
        "material_id": material.id,
        "quantity": data.quantity,
        "txn_date": data.txn_date,
        "note": data.note,
        "created_by": user.id,
    }
    created: list[MaterialTransaction] = []
    try:
        if data.type == "transfer":
            assert data.to_project_id is not None
            if data.to_project_id == project_id:
                raise DomainError("Choose a different project to transfer to", code="SAME_PROJECT")
            target = get_project(db, user, data.to_project_id, write=True)
            price = _avg_cost(db, project_id, material.id)
            group = uuid.uuid4()
            _apply(db, user.org_id, project_id, material.id, -data.quantity)
            _apply(db, user.org_id, target.id, material.id, data.quantity)
            created += [
                MaterialTransaction(
                    project_id=project_id,
                    type="transfer_out",
                    signed_quantity=-data.quantity,
                    unit_price=price,
                    transfer_group_id=group,
                    counterpart_project_id=target.id,
                    **common,
                ),
                MaterialTransaction(
                    project_id=target.id,
                    type="transfer_in",
                    signed_quantity=data.quantity,
                    unit_price=price,
                    transfer_group_id=group,
                    counterpart_project_id=project_id,
                    **common,
                ),
            ]
        else:
            if data.type == "adjusted":
                sign = 1 if data.direction == "increase" else -1
            else:
                sign = _SIGN[data.type]
            signed = data.quantity * sign
            price = data.unit_price
            if data.type == "received" and price is None:
                price = material.default_unit_price
            if data.type == "returned" and price is None:
                price = _avg_cost(db, project_id, material.id)
            _apply(db, user.org_id, project_id, material.id, signed)
            created.append(
                MaterialTransaction(
                    project_id=project_id,
                    type=data.type,
                    signed_quantity=signed,
                    unit_price=price if data.type in ("received", "returned") else None,
                    supplier_id=data.supplier_id if data.type in ("received", "returned") else None,
                    challan_no=data.challan_no,
                    task_id=data.task_id,
                    reason=(data.reason or "").strip() or None,
                    **common,
                )
            )
        db.add_all(created)
        if commit:
            db.commit()
        else:
            db.flush()
    except (Conflict, DomainError):
        db.rollback()
        raise
    return [_txn_out(db, t) for t in created]


def _txn_out(db: Session, t: MaterialTransaction) -> TxnOut:
    db.refresh(t)
    m = db.get(Material, t.material_id)
    supplier = db.get(Supplier, t.supplier_id) if t.supplier_id else None
    task = db.get(Task, t.task_id) if t.task_id else None
    other = db.get(Project, t.counterpart_project_id) if t.counterpart_project_id else None
    assert m is not None
    return TxnOut(
        id=t.id,
        project_id=t.project_id,
        material_id=t.material_id,
        material_name=m.name,
        unit=m.unit,
        type=t.type,
        quantity=t.quantity,
        signed_quantity=t.signed_quantity,
        unit_price=t.unit_price,
        total_cost=t.total_cost,
        txn_date=t.txn_date,
        supplier_id=t.supplier_id,
        supplier_name=supplier.name if supplier else None,
        challan_no=t.challan_no,
        task_id=t.task_id,
        task_name=task.name if task else None,
        counterpart_project_id=t.counterpart_project_id,
        counterpart_project_code=other.code if other else None,
        reason=t.reason,
        note=t.note,
        photo_file_id=t.photo_file_id,
        created_at=t.created_at,
        created_by=t.created_by,
    )


def list_transactions(
    db: Session,
    user: CurrentUser,
    project_id: uuid.UUID,
    params: PageParams,
    *,
    material_id: uuid.UUID | None = None,
    type_: MaterialTxnType | None = None,
    start: date | None = None,
    end: date | None = None,
) -> tuple[list[TxnOut], int]:
    get_project(db, user, project_id)
    stmt = select(MaterialTransaction).where(
        MaterialTransaction.organization_id == user.org_id,
        MaterialTransaction.project_id == project_id,
    )
    if material_id:
        stmt = stmt.where(MaterialTransaction.material_id == material_id)
    if type_:
        stmt = stmt.where(MaterialTransaction.type == type_.value)
    if start:
        stmt = stmt.where(MaterialTransaction.txn_date >= start)
    if end:
        stmt = stmt.where(MaterialTransaction.txn_date <= end)
    rows, total = paginate(
        db,
        stmt.order_by(MaterialTransaction.txn_date.desc(), MaterialTransaction.created_at.desc()),
        params,
    )
    return [_txn_out(db, t) for t in rows], total


def set_photo(
    db: Session, storage: Storage, user: CurrentUser, txn_id: uuid.UUID, upload: UploadFile
) -> TxnOut:
    _managers_only(user)
    t = db.scalar(
        select(MaterialTransaction).where(
            MaterialTransaction.id == txn_id, MaterialTransaction.organization_id == user.org_id
        )
    )
    if t is None:
        raise NotFound("Transaction not found")
    get_project(db, user, t.project_id, write=True)
    f = save_upload(
        db,
        storage,
        organization_id=user.org_id,
        kind=FileKind.MATERIAL_PHOTO,
        upload=upload,
        uploaded_by=user.id,
    )
    t.photo_file_id = f.id
    db.commit()
    return _txn_out(db, t)
