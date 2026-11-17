"""Project scope rules (docs/02-requirements.md §2.1, §3).

- Org admin: every project in the org.
- Site manager / viewer: projects they are members of.
- Contractor: projects where they hold a contract that is not cancelled (derived).
Out-of-scope projects look like "not found" (404), never "forbidden".
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.enums import ContractStatus, Role
from app.core.errors import Forbidden, NotFound
from app.modules.auth.deps import CurrentUser
from app.modules.contractors.models import Contract
from app.modules.projects.models import Project, ProjectMember


def project_ids_for(db: Session, user: CurrentUser) -> set[uuid.UUID] | None:
    """Projects the user may see. None means "all projects in the org" (org admin)."""
    if user.role == Role.ORG_ADMIN:
        return None
    if user.role in (Role.SITE_MANAGER, Role.VIEWER):
        rows = db.scalars(
            select(ProjectMember.project_id).where(
                ProjectMember.organization_id == user.org_id, ProjectMember.user_id == user.id
            )
        )
        return set(rows)
    if user.role == Role.CONTRACTOR and user.contractor_id is not None:
        rows = db.scalars(
            select(Contract.project_id).where(
                Contract.organization_id == user.org_id,
                Contract.contractor_id == user.contractor_id,
                Contract.status != ContractStatus.CANCELLED.value,
                Contract.archived_at.is_(None),
            )
        )
        return set(rows)
    return set()


def can_see(db: Session, user: CurrentUser, project_id: uuid.UUID) -> bool:
    ids = project_ids_for(db, user)
    return ids is None or project_id in ids


def get_project(
    db: Session, user: CurrentUser, project_id: uuid.UUID, *, write: bool = False
) -> Project:
    """Load a project the user can see. ``write`` = manage project data (OA, or SM member)."""
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.organization_id == user.org_id,
            Project.archived_at.is_(None),
        )
    )
    if project is None or not can_see(db, user, project_id):
        raise NotFound("Project not found")
    if write and user.role not in (Role.ORG_ADMIN, Role.SITE_MANAGER):
        raise Forbidden("You can view this project but not change it")
    return project
