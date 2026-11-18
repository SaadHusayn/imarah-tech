import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.common.enums import (
    PolicyStatus,
    ProjectStatus,
    Role,
)
from app.modules.contractors.schemas import ContractOut
from app.modules.insurance.schemas import PolicyOut
from app.modules.materials.schemas import StockRow
from app.modules.notifications.schemas import NotificationOut
from app.modules.progress.schemas import MilestoneProgress
from app.modules.safety.schemas import CountRow, SafetySummary, ViolationOut


# ---- shared blocks --------------------------------------------------------------------
class CostBreakdown(BaseModel):
    """Money spent on a project so far (DSH-01). Labour = finalized direct payroll (gross);
    contractors = payments made; materials = received + transfers in − returns − out."""

    budget: Decimal
    labour: Decimal
    contractors: Decimal
    materials: Decimal
    total: Decimal
    pct_of_budget: Decimal | None


class DayCounts(BaseModel):
    day: date
    present: int = 0
    half_day: int = 0
    absent: int = 0
    leave: int = 0


class TodayAttendance(BaseModel):
    assigned: int
    present: int
    half_day: int
    absent: int
    leave: int
    unmarked: int


class ProgressPoint(BaseModel):
    day: date
    progress_pct: Decimal
    planned_pct: Decimal


Tone = Literal["default", "good", "warn", "bad"]


class Tile(BaseModel):
    key: str
    label: str
    value: str
    hint: str | None = None
    tone: Tone = "default"
    href: str | None = None


# ---- dashboard (DSH-01/03) -------------------------------------------------------------
class ProjectCard(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    status: ProjectStatus
    progress_pct: Decimal
    time_elapsed_pct: Decimal
    on_track: bool
    overdue_tasks: int
    assigned_today: int
    present_today: int
    open_violations: int
    low_stock: int
    cost: CostBreakdown | None


class Dashboard(BaseModel):
    role: Role
    today: date
    tiles: list[Tile]
    projects: list[ProjectCard]
    attendance_trend: list[DayCounts]
    violations_by_type: list[CountRow]
    alerts: list[NotificationOut]
    contracts: list[ContractOut] | None = None


# ---- project overview (DSH-02) --------------------------------------------------------
class LowStockItem(BaseModel):
    material_id: uuid.UUID
    name: str
    unit: str
    balance: Decimal
    reorder_level: Decimal | None


class ExpiringPolicy(BaseModel):
    id: uuid.UUID
    label: str
    provider: str
    end_date: date
    status: PolicyStatus
    days_to_expiry: int


class OverviewProgress(BaseModel):
    progress_pct: Decimal
    time_elapsed_pct: Decimal
    on_track: bool
    overdue_tasks: int
    tasks: int
    tasks_done: int


class OverviewSafety(BaseModel):
    open_violations: int
    violations_30d: int
    open_incidents: int
    days_since_last_injury: int | None
    compliance_pct_30d: Decimal | None


class ProjectOverview(BaseModel):
    project_id: uuid.UUID
    today: date
    attendance_today: TodayAttendance
    progress: OverviewProgress
    safety: OverviewSafety
    low_stock: list[LowStockItem]
    expiring_insurance: list[ExpiringPolicy] | None
    uninsured_workers: int | None
    cost: CostBreakdown | None
    attendance_trend: list[DayCounts]
    progress_trend: list[ProgressPoint]


# ---- R1 attendance ---------------------------------------------------------------------
class AttendanceWorkerRow(BaseModel):
    worker_id: uuid.UUID
    full_name: str
    trade: str
    employer: str
    days: list[str | None]  # P / H / A / L per day of the range, None = not marked
    present: int
    half_day: int
    absent: int
    leave: int
    overtime_hours: Decimal
    man_days: Decimal


class AttendanceReport(BaseModel):
    project_id: uuid.UUID
    project_code: str
    project_name: str
    start: date
    end: date
    days: list[date]
    rows: list[AttendanceWorkerRow] | None  # None for viewers (totals only)
    daily: list[DayCounts]
    present: int
    half_day: int
    absent: int
    leave: int
    overtime_hours: Decimal
    man_days: Decimal


# ---- R4 contractor ledger ----------------------------------------------------------------
class LedgerPayment(BaseModel):
    id: uuid.UUID
    paid_on: date
    amount: Decimal
    method: str
    reference: str | None
    note: str | None


class LedgerContract(BaseModel):
    contract: ContractOut
    payments: list[LedgerPayment]


class LedgerReport(BaseModel):
    contracts: list[LedgerContract]
    agreed: Decimal
    paid: Decimal
    balance: Decimal


# ---- R5 materials -------------------------------------------------------------------------
class PeriodMovement(BaseModel):
    received: Decimal = Decimal(0)
    consumed: Decimal = Decimal(0)
    returned: Decimal = Decimal(0)
    transfer_in: Decimal = Decimal(0)
    transfer_out: Decimal = Decimal(0)
    adjusted: Decimal = Decimal(0)  # signed
    received_cost: Decimal = Decimal(0)


class MaterialsReportRow(StockRow):
    period: PeriodMovement


class MaterialsReport(BaseModel):
    project_id: uuid.UUID
    project_code: str
    project_name: str
    start: date
    end: date
    budget: Decimal
    material_cost: Decimal
    cost_pct_of_budget: Decimal | None
    low_stock_count: int
    period_received_cost: Decimal
    rows: list[MaterialsReportRow]


# ---- R6 progress ----------------------------------------------------------------------------
class ProgressReportUpdate(BaseModel):
    task_name: str
    milestone_name: str
    previous_pct: Decimal
    new_pct: Decimal
    effective_date: date
    note: str | None
    is_late: bool
    by: str | None


class ProgressReport(BaseModel):
    project_id: uuid.UUID
    project_code: str
    project_name: str
    start: date
    end: date
    progress_pct: Decimal
    time_elapsed_pct: Decimal
    on_track: bool
    overdue_tasks: int
    milestones: list[MilestoneProgress]
    updates: list[ProgressReportUpdate]
    series: list[ProgressPoint]
    dprs_submitted: int
    dprs_missing: list[date]
    issues_by_category: list[CountRow]


# ---- R7 safety ------------------------------------------------------------------------------
class SafetyReport(BaseModel):
    project_id: uuid.UUID
    project_code: str
    project_name: str
    summary: SafetySummary
    violations: list[ViolationOut]


# ---- R8 insurance ----------------------------------------------------------------------------
class UninsuredRow(BaseModel):
    project_id: uuid.UUID
    project_code: str
    project_name: str
    workers: int


class InsuranceReport(BaseModel):
    today: date
    policies: list[PolicyOut]
    by_status: list[CountRow]
    uninsured: list[UninsuredRow]


# ---- R9 project summary
class ProjectSummary(BaseModel):
    project_id: uuid.UUID
    code: str
    name: str
    client_name: str | None
    address: str | None
    status: ProjectStatus
    start_date: date
    expected_end_date: date
    generated_at: datetime
    overview: ProjectOverview
    milestones: list[MilestoneProgress]
    attendance_30d: DayCounts  # totals over the last 30 days (day = range start)
    man_days_30d: Decimal
    safety: SafetySummary
    stock: list[StockRow]
    contracts: list[ContractOut]
