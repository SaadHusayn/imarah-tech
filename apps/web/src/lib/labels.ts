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

export function entries<T extends Record<string, string>>(m: T): [keyof T & string, string][] {
  return Object.entries(m) as [keyof T & string, string][];
}

/** Badge variant for a status value. */
export function statusVariant(status: string): "default" | "secondary" | "outline" | "destructive" {
  if (["active", "in_progress"].includes(status)) return "default";
  if (["done", "completed", "upcoming"].includes(status)) return "secondary";
  if (["cancelled", "blocked", "left", "expired", "expiring_soon"].includes(status)) return "destructive";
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
