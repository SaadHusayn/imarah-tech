/**
 * The five reserved states. These colours carry meaning and are never used
 * decoratively elsewhere in the product.
 *
 * Status is never encoded by colour alone: every badge carries a label and a
 * shape, so the scale still reads when colour does not.
 */
export type Status = "stable" | "watch" | "elevated" | "critical" | "offline";

export type StatusShape = "circle" | "triangle" | "diamond" | "square" | "bar";

type StatusStyle = {
  label: string;
  /** Solid colour, for dots, rules and chart marks. */
  color: string;
  /** Tailwind classes for the badge surface. */
  badge: string;
  shape: StatusShape;
};

export const STATUS: Record<Status, StatusStyle> = {
  stable: {
    label: "Stable",
    color: "var(--stable)",
    badge: "bg-[#E4F2E9] text-[#1B6B3D]",
    shape: "circle",
  },
  watch: {
    label: "Watch",
    color: "var(--watch)",
    badge: "bg-[#F9EDD5] text-[#6B4A08]",
    shape: "triangle",
  },
  elevated: {
    label: "Elevated",
    color: "var(--elevated)",
    badge: "bg-[#FBE6D9] text-[#7A3711]",
    shape: "diamond",
  },
  critical: {
    label: "Critical",
    color: "var(--critical)",
    badge: "bg-[#F9E4E4] text-[#8C2626]",
    shape: "square",
  },
  offline: {
    label: "Offline",
    // Grey, not red. A dead sensor is a maintenance job, and colouring it like
    // a structural risk teaches people to ignore red.
    color: "var(--offline)",
    badge: "bg-[#ECEDEE] text-[#4F585F]",
    shape: "bar",
  },
};
