"""Import every ORM model so Base.metadata is complete (Alembic autogenerate, tests)."""

from app.common.audit import AuditLog
from app.common.models import Base
from app.modules.attendance.models import AttendanceRecord
from app.modules.auth.models import RefreshToken
from app.modules.contractors.models import Contract, Contractor, ContractorPayment
from app.modules.files.models import StoredFile
from app.modules.insurance.models import InsurancePolicy, InsurancePolicyWorker
from app.modules.integrations_cv.models import (
    CvCamera,
    CvClosedDay,
    CvDevice,
    CvDeviceProject,
    CvEnrollmentFailure,
    CvMaterialObservation,
    CvMaterialZone,
    CvSighting,
)
from app.modules.materials.models import (
    Material,
    MaterialSuggestion,
    MaterialTransaction,
    ProjectMaterialPlan,
    ProjectMaterialStock,
    Supplier,
)
from app.modules.notifications.models import Notification
from app.modules.orgs.models import Organization
from app.modules.payroll.models import PayrollLine, PayrollLineItem, PayrollRun, WorkerAdvance
from app.modules.progress.models import (
    DailyReport,
    DprIssue,
    DprPhoto,
    ProgressUpdate,
    ProgressUpdatePhoto,
)
from app.modules.projects.models import (
    Milestone,
    Project,
    ProjectMember,
    ProjectPpeRequirement,
    Task,
)
from app.modules.safety.models import IncidentPhoto, IncidentWorker, SafetyIncident, SafetyViolation
from app.modules.users.models import User
from app.modules.workforce.models import Worker, WorkerAssignment, WorkerWageRate

__all__ = [
    "AttendanceRecord",
    "AuditLog",
    "Base",
    "Contract",
    "Contractor",
    "ContractorPayment",
    "CvCamera",
    "CvClosedDay",
    "CvDevice",
    "CvDeviceProject",
    "CvEnrollmentFailure",
    "CvMaterialObservation",
    "CvMaterialZone",
    "CvSighting",
    "DailyReport",
    "DprIssue",
    "DprPhoto",
    "IncidentPhoto",
    "IncidentWorker",
    "InsurancePolicy",
    "InsurancePolicyWorker",
    "Material",
    "MaterialSuggestion",
    "MaterialTransaction",
    "Milestone",
    "Notification",
    "Organization",
    "PayrollLine",
    "PayrollLineItem",
    "PayrollRun",
    "ProgressUpdate",
    "ProgressUpdatePhoto",
    "Project",
    "ProjectMaterialPlan",
    "ProjectMaterialStock",
    "ProjectMember",
    "ProjectPpeRequirement",
    "RefreshToken",
    "SafetyIncident",
    "SafetyViolation",
    "StoredFile",
    "Supplier",
    "Task",
    "User",
    "Worker",
    "WorkerAdvance",
    "WorkerAssignment",
    "WorkerWageRate",
]
