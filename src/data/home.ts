import type { Status } from "@/lib/status";

/**
 * Demo content for the landing page. Everything here is stand-in copy for the
 * project pitch — it is replaced by live data once the pipeline lands.
 */

export const NAV_LINKS = [
  { href: "#system", label: "System" },
  { href: "#dashboard", label: "Dashboard" },
  { href: "#roadmap", label: "Roadmap" },
  { href: "#team", label: "Team" },
];

export type SensorType = {
  name: string;
  description: string;
  phase: string;
};

export const SENSOR_TYPES: SensorType[] = [
  {
    name: "Vibration",
    description:
      "Shifts in natural frequency that show up long before visible fatigue does.",
    phase: "Phase 1",
  },
  {
    name: "Tilt",
    description:
      "Differential settlement across the footprint, tracked to a hundredth of a degree.",
    phase: "Phase 1",
  },
  {
    name: "Strain",
    description:
      "Load moving through columns and facade elements as conditions change.",
    phase: "Phase 2",
  },
  {
    name: "Crack width",
    description:
      "Fixed camera nodes measuring how far a crack has opened since the last read.",
    phase: "Stretch",
  },
];

export type Metric = { label: string; value: string };

export const METRICS: Metric[] = [
  { label: "Sensors online", value: "18 / 20" },
  { label: "Peak tilt", value: "0.14°" },
  { label: "Peak strain", value: "412 µε" },
  { label: "Open alerts", value: "2" },
];

export type StatusRow = {
  title: string;
  detail: string;
  status: Status;
  /** Detail line carries live figures or IDs, so it needs tabular figures. */
  numeric?: boolean;
};

export const STATUS_ROWS: StatusRow[] = [
  {
    title: "Vibration · floors 1–8",
    detail: "Frequency within baseline envelope",
    status: "stable",
  },
  {
    title: "Strain · north facade",
    detail: "SG-07 rising for 6 days · 412 of 600 µε",
    status: "watch",
    numeric: true,
  },
  {
    title: "Tilt · east corner",
    detail: "0.14° drift since March survey",
    status: "elevated",
    numeric: true,
  },
  {
    title: "Tilt · core columns",
    detail: "2 nodes unreachable since 09:40",
    status: "offline",
  },
];

export type Tier = "committed" | "planned" | "stretch";

export type Phase = {
  name: string;
  when: string;
  description: string;
  deliverable: string;
  tier: Tier;
};

export const PHASES: Phase[] = [
  {
    name: "Sensing rig",
    when: "Sep – Nov",
    description:
      "ESP32 nodes streaming vibration and tilt from a single instrumented column, with calibration against a reference reading.",
    deliverable: "Demo: live telemetry from hardware",
    tier: "committed",
  },
  {
    name: "Pipeline and dashboard",
    when: "Nov – Feb",
    description:
      "Ingestion, time-series storage, threshold rules, and the admin web dashboard shown above.",
    deliverable: "Demo: an alert fires end to end",
    tier: "committed",
  },
  {
    name: "Analysis and mobile app",
    when: "Feb – Apr",
    description:
      "Anomaly detection over accumulated history, risk scoring per sensor group, and role-based mobile views for admins and inspectors.",
    deliverable: "Demo: generated risk report",
    tier: "planned",
  },
  {
    name: "Stretch scope",
    when: "Apr – Jun",
    description:
      "Crack-width measurement from ESP32-CAM nodes, ultrasonic pulse velocity readings entered from handheld surveys, and support for more than one building.",
    deliverable: "Not guaranteed — depends on sensor procurement",
    tier: "stretch",
  },
];

export const ROADMAP_UPDATED = "Last updated 22 Aug 2026 · currently in Phase 1";
