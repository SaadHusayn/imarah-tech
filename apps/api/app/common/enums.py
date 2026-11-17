from enum import StrEnum


class Role(StrEnum):
    SUPER_ADMIN = "super_admin"
    ORG_ADMIN = "org_admin"
    SITE_MANAGER = "site_manager"
    CONTRACTOR = "contractor"
    VIEWER = "viewer"


ORG_ROLES = (Role.ORG_ADMIN, Role.SITE_MANAGER, Role.CONTRACTOR, Role.VIEWER)


class FileKind(StrEnum):
    WORKER_PHOTO = "worker_photo"
    INSURANCE_DOC = "insurance_doc"
    MATERIAL_PHOTO = "material_photo"
    PROGRESS_PHOTO = "progress_photo"
    DPR_PHOTO = "dpr_photo"
    INCIDENT_PHOTO = "incident_photo"
    CV_SNAPSHOT = "cv_snapshot"
    CV_FACE_CROP = "cv_face_crop"
    ORG_LOGO = "org_logo"


class NotificationType(StrEnum):
    INSURANCE_EXPIRING = "insurance_expiring"
    INSURANCE_EXPIRED = "insurance_expired"
    LOW_STOCK = "low_stock"
    NEW_VIOLATION = "new_violation"
    OVERDUE_TASK = "overdue_task"
    MISSING_DPR = "missing_dpr"
    CAMERA_OFFLINE = "camera_offline"


def check_in(column: str, enum: type[StrEnum]) -> str:
    """SQL CHECK expression restricting a text column to an enum's values."""
    values = ", ".join(f"'{m.value}'" for m in enum)
    return f"{column} IN ({values})"
