import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.common.enums import NotificationType


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: NotificationType
    title: str
    body: str | None
    link: str | None
    entity_type: str | None
    entity_id: uuid.UUID | None
    read_at: datetime | None
    created_at: datetime


class UnreadCount(BaseModel):
    unread: int


class ScanResult(BaseModel):
    insurance: int = 0
    low_stock: int = 0
    overdue_task: int = 0
    missing_dpr: int = 0
    camera_offline: int = 0
