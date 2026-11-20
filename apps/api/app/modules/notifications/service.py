"""In-app notifications (NTF-01): delivery helpers, recipients and the user's inbox.

Producers call :func:`notify` with a ``dedupe_key``; the unique (user, dedupe_key) index
makes every producer idempotent, so scans can run as often as we like.
"""

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.common.enums import NotificationType, Role
from app.core.errors import NotFound
from app.core.pagination import PageParams, paginate
from app.modules.auth.deps import CurrentUser
from app.modules.notifications.models import Notification
from app.modules.projects.models import Project, ProjectMember
from app.modules.users.models import User
from app.modules.workforce.models import Worker

if TYPE_CHECKING:
    from app.modules.materials.models import MaterialSuggestion
    from app.modules.safety.models import SafetyViolation


# ---- recipients ---------------------------------------------------------------------
def _active_users(org_id: uuid.UUID) -> Any:
    return select(User.id).where(
        User.organization_id == org_id, User.is_active.is_(True), User.archived_at.is_(None)
    )


def recipients(
    db: Session,
    org_id: uuid.UUID,
    *,
    project_ids: Iterable[uuid.UUID] = (),
    contractor_id: uuid.UUID | None = None,
) -> set[uuid.UUID]:
    """Org admins + site managers of the given projects (+ the contractor's login)."""
    base = _active_users(org_id)
    ids = set(db.scalars(base.where(User.role == Role.ORG_ADMIN.value)))
    pids = list(set(project_ids))
    if pids:
        ids |= set(
            db.scalars(
                base.where(
                    User.role == Role.SITE_MANAGER.value,
                    User.id.in_(
                        select(ProjectMember.user_id).where(ProjectMember.project_id.in_(pids))
                    ),
                )
            )
        )
    if contractor_id:
        ids |= set(
            db.scalars(
                base.where(User.role == Role.CONTRACTOR.value, User.contractor_id == contractor_id)
            )
        )
    return ids


def notify(
    db: Session,
    org_id: uuid.UUID,
    user_ids: Iterable[uuid.UUID],
    *,
    type_: NotificationType,
    title: str,
    dedupe_key: str,
    body: str | None = None,
    link: str | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
) -> int:
    """Insert one notification per user unless that user already has ``dedupe_key``.

    Returns how many were created. Does not commit (the caller owns the transaction).
    """
    rows = [
        {
            "organization_id": org_id,
            "user_id": uid,
            "type": type_.value,
            "title": title[:200],
            "body": body,
            "link": link,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "dedupe_key": dedupe_key,
        }
        for uid in set(user_ids)
    ]
    if not rows:
        return 0
    res = db.execute(
        insert(Notification)
        .values(rows)
        .on_conflict_do_nothing(constraint="uq_notifications_user_dedupe")
        .returning(Notification.id)
    )
    return len(res.all())


# ---- inbox ----------------------------------------------------------------------------
def _mine(user: CurrentUser) -> Any:
    return select(Notification).where(
        Notification.organization_id == user.org_id, Notification.user_id == user.id
    )


def list_notifications(
    db: Session, user: CurrentUser, params: PageParams, *, unread: bool = False
) -> tuple[list[Notification], int]:
    stmt = _mine(user)
    if unread:
        stmt = stmt.where(Notification.read_at.is_(None))
    return paginate(db, stmt.order_by(Notification.created_at.desc(), Notification.id), params)


def unread_count(db: Session, user: CurrentUser) -> int:
    return int(
        db.scalar(
            select(func.count()).where(
                Notification.organization_id == user.org_id,
                Notification.user_id == user.id,
                Notification.read_at.is_(None),
            )
        )
        or 0
    )


def mark_read(db: Session, user: CurrentUser, notification_id: uuid.UUID) -> Notification:
    n = db.scalar(_mine(user).where(Notification.id == notification_id))
    if n is None:
        raise NotFound("Notification not found")
    if n.read_at is None:
        n.read_at = datetime.now(UTC)
        db.commit()
    return n


def mark_all_read(db: Session, user: CurrentUser) -> int:
    res = db.execute(
        update(Notification)
        .where(
            Notification.organization_id == user.org_id,
            Notification.user_id == user.id,
            Notification.read_at.is_(None),
        )
        .values(read_at=datetime.now(UTC))
    )
    db.commit()
    return int(res.rowcount or 0)  # type: ignore[attr-defined]


# ---- safety (event-driven)
VIOLATION_LABEL = {
    "no_helmet": "no helmet",
    "no_vest": "no vest",
    "no_gloves": "no gloves",
    "no_boots": "no boots",
    "no_harness": "no harness",
    "no_mask": "no mask",
}


def notify_violation(db: Session, v: "SafetyViolation") -> int:
    """Called right after a violation is stored (manual or CV). Caller commits."""
    project = db.get(Project, v.project_id)
    if project is None:
        return 0
    who = "Unidentified worker"
    if v.worker_id:
        w = db.get(Worker, v.worker_id)
        who = w.full_name if w else who
    kinds = ", ".join(VIOLATION_LABEL.get(t, t) for t in v.violation_types)
    return notify(
        db,
        v.organization_id,
        recipients(
            db, v.organization_id, project_ids=[v.project_id], contractor_id=v.contractor_id
        ),
        type_=NotificationType.NEW_VIOLATION,
        title=f"Safety violation at {project.code}: {kinds}",
        body=f"{who} · {'camera' if v.source == 'cv' else 'reported manually'}.",
        link=f"/projects/{v.project_id}/safety",
        entity_type="safety_violation",
        entity_id=v.id,
        dedupe_key=f"new_violation:{v.id}",
    )


def notify_material_suggestion(db: Session, s: "MaterialSuggestion", material_name: str) -> int:
    """Materials camera thinks stock was used (D-062): ask OA + project SMs to confirm.
    Caller commits."""
    project = db.get(Project, s.project_id)
    if project is None:
        return 0
    what = (
        f"{s.items_count} × {s.label}"
        if s.kind == "items" and s.items_count
        else f"zone {s.zone_key} emptied"
    )
    return notify(
        db,
        s.organization_id,
        recipients(db, s.organization_id, project_ids=[s.project_id]),
        type_=NotificationType.MATERIAL_SUGGESTION,
        title=f"Camera at {project.code}: {material_name} used? Confirm consumption",
        body=f"{what} · camera {s.camera_id}.",
        link=f"/projects/{s.project_id}/materials",
        entity_type="material_suggestion",
        entity_id=s.id,
        dedupe_key=f"material_suggestion:{s.id}",
    )
