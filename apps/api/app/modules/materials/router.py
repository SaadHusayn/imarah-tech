import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.common.enums import MaterialTxnType
from app.core.db import get_db
from app.core.pagination import Page, PageParams, page_params
from app.core.storage import Storage, get_storage
from app.modules.auth.deps import CurrentUser, require_org_user
from app.modules.materials import camera, service
from app.modules.materials.schemas import (
    CameraView,
    MaterialCreate,
    MaterialOut,
    MaterialUpdate,
    PlansUpdate,
    StockView,
    SuggestionConfirm,
    SuggestionOut,
    SupplierCreate,
    SupplierOut,
    SupplierUpdate,
    TxnCreate,
    TxnOut,
)

router = APIRouter(tags=["materials"])
User = Depends(require_org_user)
Db = Depends(get_db)


@router.get("/materials", response_model=list[MaterialOut])
def list_materials(
    q: str | None = Query(None, max_length=100), user: CurrentUser = User, db: Session = Db
) -> list[MaterialOut]:
    return [MaterialOut.model_validate(m) for m in service.list_materials(db, user, q)]


@router.post("/materials", response_model=MaterialOut, status_code=201)
def create_material(
    data: MaterialCreate, user: CurrentUser = User, db: Session = Db
) -> MaterialOut:
    return MaterialOut.model_validate(service.create_material(db, user, data))


@router.patch("/materials/{material_id}", response_model=MaterialOut)
def update_material(
    material_id: uuid.UUID, data: MaterialUpdate, user: CurrentUser = User, db: Session = Db
) -> MaterialOut:
    return MaterialOut.model_validate(service.update_material(db, user, material_id, data))


@router.delete("/materials/{material_id}", status_code=204)
def archive_material(
    material_id: uuid.UUID, user: CurrentUser = User, db: Session = Db
) -> Response:
    service.archive_material(db, user, material_id)
    return Response(status_code=204)


@router.get("/suppliers", response_model=Page[SupplierOut])
def list_suppliers(
    q: str | None = Query(None, max_length=100),
    params: PageParams = Depends(page_params),
    user: CurrentUser = User,
    db: Session = Db,
) -> Page[SupplierOut]:
    rows, total = service.list_suppliers(db, user, params, q)
    return Page[SupplierOut](
        items=[SupplierOut.model_validate(s) for s in rows],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("/suppliers", response_model=SupplierOut, status_code=201)
def create_supplier(
    data: SupplierCreate, user: CurrentUser = User, db: Session = Db
) -> SupplierOut:
    return SupplierOut.model_validate(service.create_supplier(db, user, data))


@router.patch("/suppliers/{supplier_id}", response_model=SupplierOut)
def update_supplier(
    supplier_id: uuid.UUID, data: SupplierUpdate, user: CurrentUser = User, db: Session = Db
) -> SupplierOut:
    return SupplierOut.model_validate(service.update_supplier(db, user, supplier_id, data))


@router.delete("/suppliers/{supplier_id}", status_code=204)
def archive_supplier(
    supplier_id: uuid.UUID, user: CurrentUser = User, db: Session = Db
) -> Response:
    service.archive_supplier(db, user, supplier_id)
    return Response(status_code=204)


@router.get("/projects/{project_id}/stock", response_model=StockView)
def stock(project_id: uuid.UUID, user: CurrentUser = User, db: Session = Db) -> StockView:
    return service.stock_view(db, user, project_id)


@router.put("/projects/{project_id}/material-plans", response_model=StockView)
def set_plans(
    project_id: uuid.UUID, data: PlansUpdate, user: CurrentUser = User, db: Session = Db
) -> StockView:
    return service.set_plans(db, user, project_id, data.items)


@router.get("/projects/{project_id}/material-transactions", response_model=Page[TxnOut])
def list_transactions(
    project_id: uuid.UUID,
    material_id: uuid.UUID | None = Query(None),
    type: MaterialTxnType | None = Query(None),
    from_: date | None = Query(None, alias="from"),
    to: date | None = Query(None),
    params: PageParams = Depends(page_params),
    user: CurrentUser = User,
    db: Session = Db,
) -> Page[TxnOut]:
    items, total = service.list_transactions(
        db, user, project_id, params, material_id=material_id, type_=type, start=from_, end=to
    )
    return Page[TxnOut](items=items, total=total, page=params.page, page_size=params.page_size)


@router.post(
    "/projects/{project_id}/material-transactions",
    response_model=list[TxnOut],
    status_code=201,
    description="Returns one row, or two for a transfer (out + in).",
)
def create_transaction(
    project_id: uuid.UUID, data: TxnCreate, user: CurrentUser = User, db: Session = Db
) -> list[TxnOut]:
    return service.create_transaction(db, user, project_id, data)


@router.post("/material-transactions/{txn_id}/photo", response_model=TxnOut)
def upload_photo(
    txn_id: uuid.UUID,
    file: UploadFile = File(...),
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Depends(get_storage),
) -> TxnOut:
    return service.set_photo(db, storage, user, txn_id, file)


# ---- materials camera (D-062) -------------------------------------------------------------
Store = Depends(get_storage)


@router.get("/projects/{project_id}/materials-camera", response_model=CameraView)
def camera_view(
    project_id: uuid.UUID, user: CurrentUser = User, db: Session = Db, storage: Storage = Store
) -> CameraView:
    return camera.camera_view(db, storage, user, project_id)


@router.get("/projects/{project_id}/material-suggestions", response_model=Page[SuggestionOut])
def list_suggestions(
    project_id: uuid.UUID,
    status: Literal["pending", "confirmed", "dismissed"] | None = None,
    params: PageParams = Depends(page_params),
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> Page[SuggestionOut]:
    items, total = camera.list_suggestions(db, storage, user, project_id, params, status)
    return Page[SuggestionOut](
        items=items, total=total, page=params.page, page_size=params.page_size
    )


@router.post(
    "/projects/{project_id}/material-suggestions/{suggestion_id}/confirm",
    response_model=SuggestionOut,
)
def confirm_suggestion(
    project_id: uuid.UUID,
    suggestion_id: uuid.UUID,
    data: SuggestionConfirm,
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> SuggestionOut:
    return camera.confirm(db, storage, user, project_id, suggestion_id, data)


@router.post(
    "/projects/{project_id}/material-suggestions/{suggestion_id}/dismiss",
    response_model=SuggestionOut,
)
def dismiss_suggestion(
    project_id: uuid.UUID,
    suggestion_id: uuid.UUID,
    user: CurrentUser = User,
    db: Session = Db,
    storage: Storage = Store,
) -> SuggestionOut:
    return camera.dismiss(db, storage, user, project_id, suggestion_id)
