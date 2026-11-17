"""Import every ORM model so Base.metadata is complete (Alembic autogenerate, tests)."""

from app.common.audit import AuditLog
from app.common.models import Base
from app.modules.auth.models import RefreshToken
from app.modules.files.models import StoredFile
from app.modules.notifications.models import Notification
from app.modules.orgs.models import Organization
from app.modules.users.models import User

__all__ = [
    "AuditLog",
    "Base",
    "Notification",
    "Organization",
    "RefreshToken",
    "StoredFile",
    "User",
]
