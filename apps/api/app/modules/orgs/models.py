import uuid
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Audited, Base, UUIDPk


class Organization(UUIDPk, Audited, Base):
    __tablename__ = "organizations"
    __table_args__ = (CheckConstraint("char_length(name) > 0", name="name_not_empty"),)

    name: Mapped[str] = mapped_column(Text, nullable=False)
    logo_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        # files.organization_id -> organizations is the other side of this cycle
        ForeignKey("files.id", ondelete="SET NULL", use_alter=True),
        nullable=True,
    )
    timezone: Mapped[str] = mapped_column(Text, nullable=False, server_default="Asia/Karachi")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default="PKR")
    settings: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
