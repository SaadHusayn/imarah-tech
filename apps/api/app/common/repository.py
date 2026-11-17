"""Tenant-scoped repository base.

Every query built here is filtered by the caller's organization. Repositories never
take organization_id from request bodies (docs/03-architecture.md §4.2).
"""

import uuid
from datetime import UTC, datetime
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.core.pagination import PageParams, paginate

M = TypeVar("M")


class TenantRepository(Generic[M]):
    model: type[M]
    not_found_message = "Resource not found"

    def __init__(self, db: Session, organization_id: uuid.UUID) -> None:
        self.db = db
        self.organization_id = organization_id

    # -- queries ---------------------------------------------------------
    def query(self, *, include_archived: bool = False) -> Select[M]:
        model: Any = self.model
        stmt = select(self.model).where(model.organization_id == self.organization_id)
        if not include_archived and hasattr(model, "archived_at"):
            stmt = stmt.where(model.archived_at.is_(None))
        return stmt

    def get(self, id_: uuid.UUID, *, include_archived: bool = False) -> M | None:
        model: Any = self.model
        return self.db.scalar(self.query(include_archived=include_archived).where(model.id == id_))

    def get_or_404(self, id_: uuid.UUID, *, include_archived: bool = False) -> M:
        obj = self.get(id_, include_archived=include_archived)
        if obj is None:
            raise NotFound(self.not_found_message)
        return obj

    def list_page(self, stmt: Select[M], params: PageParams) -> tuple[list[M], int]:
        return paginate(self.db, stmt, params)

    # -- writes ----------------------------------------------------------
    def add(self, obj: M, *, actor_id: uuid.UUID | None = None) -> M:
        target: Any = obj
        target.organization_id = self.organization_id
        if hasattr(target, "created_by") and actor_id is not None:
            target.created_by = actor_id
        self.db.add(obj)
        self.db.flush()
        return obj

    def touch(self, obj: M, *, actor_id: uuid.UUID | None) -> None:
        target: Any = obj
        if hasattr(target, "updated_by"):
            target.updated_by = actor_id

    def archive(self, obj: M, *, actor_id: uuid.UUID | None) -> None:
        target: Any = obj
        target.archived_at = datetime.now(UTC)
        target.archived_by = actor_id
        self.db.flush()
