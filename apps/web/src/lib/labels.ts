/** Human labels for API enum values (keep in sync with apps/api/app/common/enums.py). */

export const PROJECT_STATUS = {
  planning: "Planning",
  active: "Active",
  on_hold: "On hold",
  completed: "Completed",
} as const;

export const TASK_STATUS = {
  not_started: "Not started",
  in_progress: "In progress",
  blocked: "Blocked",
  done: "Done",
} as const;

export const MILESTONE_STATUS = {
  not_started: "Not started",
  in_progress: "In progress",
  done: "Done",
} as const;

export const CONTRACT_STATUS = {
  draft: "Draft",
  active: "Active",
  completed: "Completed",
  cancelled: "Cancelled",
} as const;

export const PAYMENT_METHOD = {
  cash: "Cash",
  bank: "Bank transfer",
  cheque: "Cheque",
  jazzcash: "JazzCash",
  easypaisa: "Easypaisa",
} as const;

export const TRADE = {
  mason: "Mason",
  carpenter: "Carpenter",
  electrician: "Electrician",
  plumber: "Plumber",
  steel_fixer: "Steel fixer",
  labourer: "Labourer",
  helper: "Helper",
  other: "Other",
} as const;

export const SKILL = {
  skilled: "Skilled",
  semi_skilled: "Semi-skilled",
  unskilled: "Unskilled",
} as const;

export const WORKER_STATUS = {
  active: "Active",
  inactive: "Inactive",
  left: "Left",
} as const;

export const WAGE_TYPE = {
  daily: "Daily wage",
  monthly: "Monthly salary",
} as const;

export const PPE_ITEM = {
  helmet: "Helmet",
  vest: "Hi-vis vest",
  boots: "Safety boots",
  gloves: "Gloves",
  mask: "Dust mask",
  harness: "Harness",
} as const;

export const ACCOUNT_TYPE = {
  bank: "Bank",
  jazzcash: "JazzCash",
  easypaisa: "Easypaisa",
} as const;

export function entries<T extends Record<string, string>>(
  m: T,
): [keyof T & string, string][] {
  return Object.entries(m) as [keyof T & string, string][];
}

/** Badge variant for a status value. */
export function statusVariant(
  status: string,
): "default" | "secondary" | "outline" | "destructive" {
  if (["active", "in_progress", "submitted", "investigating"].includes(status))
    return "default";
  if (
    [
      "done",
      "completed",
      "upcoming",
      "resolved",
      "closed",
      "dismissed",
    ].includes(status)
  )
    return "secondary";
  if (
    [
      "cancelled",
      "blocked",
      "left",
      "expired",
      "expiring_soon",
      "open",
      "critical",
      "high",
    ].includes(status)
  )
    return "destructive";
  return "outline";
}

export const MATERIAL_CATEGORY = {
  cement: "Cement",
  steel: "Steel",
  sand: "Sand",
  bricks: "Bricks",
  aggregate: "Aggregate",
  wood: "Wood",
  electrical: "Electrical",
  plumbing: "Plumbing",
  paint: "Paint",
  other: "Other",
} as const;

export const MATERIAL_UNIT = {
  bag: "bag",
  ton: "ton",
  kg: "kg",
  cft: "cft",
  nos: "nos",
  m: "m",
  sqft: "sq ft",
  litre: "litre",
} as const;

export const TXN_TYPE = {
  received: "Received",
  consumed: "Used",
  returned: "Returned",
  transfer_out: "Transferred out",
  transfer_in: "Transferred in",
  adjusted: "Adjusted",
} as const;

export const POLICY_TYPE = {
  accident: "Accident",
  life: "Life",
  health: "Health",
  group_life: "Group life",
  car: "Contractor's all risk (CAR)",
  third_party: "Third-party liability",
  social_security: "Social security / EOBI",
  other: "Other",
} as const;

export const POLICY_STATUS = {
  upcoming: "Not started",
  active: "Active",
  expiring_soon: "Expiring soon",
  expired: "Expired",
} as const;

export const WEATHER = {
  clear: "Clear",
  hot: "Hot",
  cloudy: "Cloudy",
  rain: "Rain",
  dust_storm: "Dust storm",
  cold: "Cold",
  other: "Other",
} as const;

export const ISSUE_CATEGORY = {
  material_shortage: "Material shortage",
  labour_shortage: "Labour shortage",
  weather: "Weather",
  design_change: "Design change",
  equipment: "Equipment",
  safety: "Safety",
  other: "Other",
} as const;

export const VIOLATION_TYPE = {
  no_helmet: "No helmet",
  no_vest: "No vest",
  no_boots: "No boots",
  no_gloves: "No gloves",
  no_mask: "No mask",
  no_harness: "No harness",
} as const;

export const VIOLATION_STATUS = {
  open: "Open",
  acknowledged: "Acknowledged",
  resolved: "Resolved",
  dismissed: "Dismissed",
} as const;

export const INCIDENT_TYPE = {
  near_miss: "Near miss",
  injury: "Injury",
  property_damage: "Property damage",
  fatality: "Fatality",
} as const;

export const SEVERITY = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
} as const;

export const INCIDENT_STATUS = {
  open: "Open",
  investigating: "Investigating",
  closed: "Closed",
} as const;

export const ATTENDANCE_FLAG: Record<string, string> = {
  low_confidence: "Low match score",
  single_sighting: "Seen once only",
  liveness_failed: "Liveness failed",
  missing_exit: "No check-out scan",
  missing_entry: "No check-in scan",
  short_hours: "Short hours",
};

export const SIGHTING_NOTE: Record<string, string> = {
  low_confidence: "Not applied — score below threshold",
  liveness_failed: "Not applied — liveness failed",
  manual_record_exists: "Not applied — manager already marked this day",
  payroll_locked: "Not applied — payroll finalized",
};
