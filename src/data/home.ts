import type { Status } from "@/lib/status";

/**
 * Content for the landing page. This is the pitch copy for the project, so it
 * lives here rather than inside the components. Live figures replace the
 * sample readings once the pipeline lands.
 */

export const NAV_LINKS = [
  { href: "#system", label: "How it works" },
  { href: "#sensors", label: "Sensors" },
  { href: "#ar", label: "AR view" },
  { href: "#dashboard", label: "Dashboard" },
  { href: "#app", label: "The app" },
  { href: "#roadmap", label: "Roadmap" },
];

/* ---------------------------------------------------------------- pipeline */

export type PipelineStep = {
  step: string;
  title: string;
  hardware: string;
  description: string;
};

export const PIPELINE_STEPS: PipelineStep[] = [
  {
    step: "01",
    title: "Nodes read the building",
    hardware: "ESP32, ESP32-CAM, LiDAR",
    description:
      "Cameras, laser distance sensors and small ESP32 boards sit on columns, walls, risers and tanks. Each one wakes up, takes a reading, and goes quiet again.",
  },
  {
    step: "02",
    title: "A gateway collects it on site",
    hardware: "Raspberry Pi",
    description:
      "One gateway per building gathers everything over the local network, throws away obvious noise, and keeps holding the data when the internet drops.",
  },
  {
    step: "03",
    title: "The cloud does the thinking",
    hardware: "Database and risk engine",
    description:
      "Every reading is kept with the sensor and the time it came from. Thresholds, trend fitting and anomaly checks then turn that history into a health index and a status.",
  },
  {
    step: "04",
    title: "People see what matters",
    hardware: "Web and mobile app",
    description:
      "Management gets the whole building, site staff get today's jobs, and residents get their own apartment. Same data, three ways in.",
  },
];

/* ----------------------------------------------------------------- sensing */

export type SensorType = {
  name: string;
  hardware: string;
  description: string;
  phase: string;
};

export const SENSOR_TYPES: SensorType[] = [
  {
    name: "Camera",
    hardware: "ESP32-CAM node",
    description:
      "A camera fixed in front of a column, a joint or a crack, photographing the same spot on a schedule so today can be laid over last month.",
    phase: "Phase 1",
  },
  {
    name: "Laser distance",
    hardware: "LiDAR time of flight node",
    description:
      "Millimetre distances to walls, columns and ceilings. Room geometry that can be measured again next month to see what has moved.",
    phase: "Phase 1",
  },
  {
    name: "Vibration",
    hardware: "Accelerometer node",
    description:
      "How the building moves and how fast it settles again. A shift in natural frequency shows up long before anything is visible.",
    phase: "Phase 2",
  },
  {
    name: "Tilt",
    hardware: "Inclinometer node",
    description:
      "Whether one corner is going down faster than the rest, tracked to a hundredth of a degree against the last survey.",
    phase: "Phase 2",
  },
  {
    name: "Crack width",
    hardware: "Camera and LiDAR together",
    description:
      "The opening of a crack measured from the camera images, with the laser distance giving the scale so a photo becomes a millimetre figure.",
    phase: "Phase 2",
  },
  {
    name: "Ultrasonic pulse velocity",
    hardware: "Handheld survey",
    description:
      "How quickly a pulse travels through concrete, which tells you about voids and quality inside a member you cannot see into.",
    phase: "Optional",
  },
  {
    name: "Water and drainage",
    hardware: "Level and flow node",
    description:
      "Sump levels, tank levels and flow through the main risers, so a blockage is caught while it is still just a blockage.",
    phase: "Optional",
  },
  {
    name: "Power",
    hardware: "Current clamp node",
    description:
      "Load on each distribution board, with the odd draw that usually means a failing motor or a fault worth looking at.",
    phase: "Optional",
  },
];

/* ---------------------------------------------------------------------- ar */

export const AR = {
  eyebrow: "Phase 1",
  title: "Hold up a phone and the readings stay where they belong.",
  body: [
    "The camera and the laser sensor do more than take readings. Together they give the app a model of the room, which means a reading can be pinned to the exact spot it came from.",
    "Walk up to a column, hold up the phone, and the crack you are looking at carries its own history: how wide it was in March, how wide it is now, and what the last person who checked it wrote down.",
  ],
  points: [
    "Sensor nodes appear on the wall they are actually fixed to",
    "Cracks and joints keep their measurement history in place",
    "A technician sees the job in front of them, not on a floor plan",
    "Nothing has to be found twice, because the phone remembers where it was",
  ],
};

/* --------------------------------------------------------------- dashboard */

export const HEALTH = {
  value: "82",
  scaleNote: "out of 100",
  trend: "Down 4 points since the March survey",
  projection:
    "If the north facade keeps moving at the current rate, this reaches 74 by June. That is enough notice to budget for the work instead of reacting to it.",
  /** 12 monthly points, then the dashed projection that continues them. */
  history: [92, 91, 91, 90, 90, 89, 88, 86, 85, 84, 83, 82],
  forecast: [82, 80, 78, 76, 74],
};

export type Metric = { label: string; value: string };

export const METRICS: Metric[] = [
  { label: "Nodes reporting", value: "18 / 20" },
  { label: "Open alerts", value: "3" },
  { label: "Peak tilt", value: "0.14°" },
  { label: "Peak strain", value: "412 µε" },
];

export type StatusRow = {
  title: string;
  detail: string;
  action: string;
  status: Status;
  /** Detail line carries live figures or IDs, so it needs tabular figures. */
  numeric?: boolean;
};

export const STATUS_ROWS: StatusRow[] = [
  {
    title: "Structure, floors 1 to 8",
    detail: "Frequency is holding inside the baseline envelope",
    action: "Nothing to do. Next automatic review in 7 days.",
    status: "stable",
  },
  {
    title: "Crack width, north facade",
    detail: "CW-07 has widened for 6 days, now 0.41 of 0.60 mm",
    action: "Book a visual check within two weeks.",
    status: "watch",
    numeric: true,
  },
  {
    title: "Tilt, east corner",
    detail: "0.14° of drift since the March survey",
    action: "Send the trend report to the structural engineer this week.",
    status: "elevated",
    numeric: true,
  },
  {
    title: "Drainage, basement sump",
    detail: "Level has been above the alarm mark for 40 minutes",
    action: "Call the on-call plumber now.",
    status: "critical",
    numeric: true,
  },
  {
    title: "Tilt, core columns",
    detail: "2 nodes stopped reporting at 09:40",
    action: "Battery swap on the next site walk.",
    status: "offline",
    numeric: true,
  },
];

/* -------------------------------------------------------------------- apps */

export type Role = {
  name: string;
  who: string;
  points: string[];
};

export const ROLES: Role[] = [
  {
    name: "Management",
    who: "Owners and building managers",
    points: [
      "Every building in one list, each with its own health index and open alerts",
      "Staff records, shifts and who is responsible for what",
      "Room and apartment allocation, with the history of who was where",
      "Reports written in plain language, ready to hand to an engineer",
    ],
  },
  {
    name: "Site team",
    who: "Technicians, guards and cleaners",
    points: [
      "Today's jobs, in order, with the location marked on the floor plan",
      "The node that needs a battery and the panel that needs a look",
      "A short checklist that closes the job and proves it was done",
      "Photos and notes attached to the sensor they belong to",
    ],
  },
  {
    name: "Residents",
    who: "The people who actually live there",
    points: [
      "Apartment details, documents and bills in one place",
      "One button to call a plumber, an electrician or a cleaner",
      "Notices from management, without the group chat",
      "A straight answer when they ask whether the building is safe",
    ],
  },
];

/* ------------------------------------------------------------------ vision */

export type VisionItem = { title: string; description: string };

export const VISION: VisionItem[] = [
  {
    title: "One building, then a portfolio",
    description:
      "The first version watches one structure. The same gateway and the same database should carry a second building, then a street of them, without anything being rebuilt.",
  },
  {
    title: "Prevention instead of repair",
    description:
      "A crack measured every day for a year tells you when to act. We want the system to say what is likely to need money in six months, while there is still time to plan for it.",
  },
  {
    title: "Everything under one roof",
    description:
      "Structure, drainage, power and people all sit in the same building, so they should sit in the same app. Splitting them across four systems is how things get missed.",
  },
  {
    title: "Answers, not raw numbers",
    description:
      "Nobody managing a building wants a spreadsheet of accelerometer output. They want to know what is fine, what needs watching, and who to call today.",
  },
];

/* ----------------------------------------------------------------- roadmap */

export type Tier = "committed" | "planned" | "optional";

export type Phase = {
  name: string;
  when: string;
  description: string;
  deliverable: string;
  tier: Tier;
};

export const PHASES: Phase[] = [
  {
    name: "Phase 1: see the building",
    when: "Sep to Nov",
    description:
      "ESP32-CAM nodes and LiDAR distance nodes on one instrumented column, a Raspberry Pi gateway collecting them on site, and the augmented reality view that pins what they read to the spot it came from.",
    deliverable: "Demo: point a phone at a column and read it",
    tier: "committed",
  },
  {
    name: "Phase 2: measure it",
    when: "Nov to Feb",
    description:
      "Vibration, tilt and crack width added on top of the same gateway, then ingestion into the cloud database, threshold rules, the alert path, and the web dashboard that management logs into.",
    deliverable: "Demo: an alert fires from sensor to screen",
    tier: "committed",
  },
  {
    name: "Phase 3: explain it",
    when: "Feb to Apr",
    description:
      "Health index and trend projections over the history collected by then, risk scoring per system, and the mobile app with the management, site team and resident views.",
    deliverable: "Demo: a generated risk report and a service request",
    tier: "planned",
  },
  {
    name: "Optional: the rest of the building",
    when: "Apr to Jun",
    description:
      "Ultrasonic pulse velocity readings entered from handheld surveys, drainage and power monitoring, and support for more than one building.",
    deliverable: "Not guaranteed. Depends on how sensor procurement goes.",
    tier: "optional",
  },
];

export const ROADMAP_UPDATED = "Last updated 22 Aug 2026 · currently in Phase 1";
