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
    MATERIAL_SUGGESTION = "material_suggestion"


class ProjectStatus(StrEnum):
    PLANNING = "planning"
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"


class PpeItem(StrEnum):
    HELMET = "helmet"
    VEST = "vest"
    BOOTS = "boots"
    GLOVES = "gloves"
    MASK = "mask"
    HARNESS = "harness"


class MilestoneStatus(StrEnum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class TaskStatus(StrEnum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"


class ContractorType(StrEnum):
    INDIVIDUAL = "individual"
    FIRM = "firm"


class ActiveStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class ContractStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class PaymentMethod(StrEnum):
    CASH = "cash"
    BANK = "bank"
    CHEQUE = "cheque"
    JAZZCASH = "jazzcash"
    EASYPAISA = "easypaisa"


class Trade(StrEnum):
    MASON = "mason"
    CARPENTER = "carpenter"
    ELECTRICIAN = "electrician"
    PLUMBER = "plumber"
    STEEL_FIXER = "steel_fixer"
    LABOURER = "labourer"
    HELPER = "helper"
    OTHER = "other"


class SkillLevel(StrEnum):
    SKILLED = "skilled"
    SEMI_SKILLED = "semi_skilled"
    UNSKILLED = "unskilled"


class WorkerStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    LEFT = "left"


class PaymentAccountType(StrEnum):
    BANK = "bank"
    JAZZCASH = "jazzcash"
    EASYPAISA = "easypaisa"


class WageType(StrEnum):
    DAILY = "daily"
    MONTHLY = "monthly"


class AttendanceStatus(StrEnum):
    PRESENT = "present"
    ABSENT = "absent"
    HALF_DAY = "half_day"
    LEAVE = "leave"


class AttendanceSource(StrEnum):
    MANUAL = "manual"
    CV = "cv"


class AttendanceFlag(StrEnum):
    LOW_CONFIDENCE = "low_confidence"
    SINGLE_SIGHTING = "single_sighting"
    LIVENESS_FAILED = "liveness_failed"
    MISSING_EXIT = "missing_exit"
    MISSING_ENTRY = "missing_entry"
    SHORT_HOURS = "short_hours"


class PayrollScope(StrEnum):
    DIRECT = "direct"
    CONTRACTOR = "contractor"


class PayrollStatus(StrEnum):
    DRAFT = "draft"
    REVIEW = "review"
    FINALIZED = "finalized"
    PAID = "paid"


class LineItemType(StrEnum):
    BONUS = "bonus"
    ALLOWANCE = "allowance"
    DEDUCTION = "deduction"
    ADVANCE_RECOVERY = "advance_recovery"


class MaterialCategory(StrEnum):
    CEMENT = "cement"
    STEEL = "steel"
    SAND = "sand"
    BRICKS = "bricks"
    AGGREGATE = "aggregate"
    WOOD = "wood"
    ELECTRICAL = "electrical"
    PLUMBING = "plumbing"
    PAINT = "paint"
    OTHER = "other"


class MaterialUnit(StrEnum):
    BAG = "bag"
    TON = "ton"
    KG = "kg"
    CFT = "cft"
    NOS = "nos"
    M = "m"
    SQFT = "sqft"
    LITRE = "litre"


class MaterialTxnType(StrEnum):
    RECEIVED = "received"
    CONSUMED = "consumed"
    RETURNED = "returned"
    TRANSFER_OUT = "transfer_out"
    TRANSFER_IN = "transfer_in"
    ADJUSTED = "adjusted"


class InsuranceScope(StrEnum):
    WORKER = "worker"
    PROJECT = "project"


class PolicyType(StrEnum):
    ACCIDENT = "accident"
    LIFE = "life"
    HEALTH = "health"
    GROUP_LIFE = "group_life"
    CAR = "car"
    THIRD_PARTY = "third_party"
    SOCIAL_SECURITY = "social_security"
    OTHER = "other"


class PolicyStatus(StrEnum):
    UPCOMING = "upcoming"
    ACTIVE = "active"
    EXPIRING_SOON = "expiring_soon"
    EXPIRED = "expired"


class Weather(StrEnum):
    CLEAR = "clear"
    HOT = "hot"
    CLOUDY = "cloudy"
    RAIN = "rain"
    DUST_STORM = "dust_storm"
    COLD = "cold"
    OTHER = "other"


class DprStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"


class IssueCategory(StrEnum):
    MATERIAL_SHORTAGE = "material_shortage"
    LABOUR_SHORTAGE = "labour_shortage"
    WEATHER = "weather"
    DESIGN_CHANGE = "design_change"
    EQUIPMENT = "equipment"
    SAFETY = "safety"
    OTHER = "other"


class ViolationType(StrEnum):
    NO_HELMET = "no_helmet"
    NO_VEST = "no_vest"
    NO_BOOTS = "no_boots"
    NO_GLOVES = "no_gloves"
    NO_MASK = "no_mask"
    NO_HARNESS = "no_harness"


class ViolationStatus(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class IncidentType(StrEnum):
    NEAR_MISS = "near_miss"
    INJURY = "injury"
    PROPERTY_DAMAGE = "property_damage"
    FATALITY = "fatality"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class IncidentStatus(StrEnum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    CLOSED = "closed"


def check_in(column: str, enum: type[StrEnum]) -> str:
    """SQL CHECK expression restricting a text column to an enum's values."""
    values = ", ".join(f"'{m.value}'" for m in enum)
    return f"{column} IN ({values})"
