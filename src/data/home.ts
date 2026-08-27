import type { Status } from "@/lib/status";

/**
 * Content for the landing page, taken from the FYP proposal
 * "AIoT-Based Autonomous Structural Health Monitoring and Integrated Building
 * Management Platform Using Low-Cost Sensor Fusion and Augmented Reality".
 * Sample readings are replaced by live data once the pipeline lands.
 */

export const PROJECT = {
  name: "imarah.tech",
  site: "https://imarah.tech",
  title:
    "AIoT-Based Autonomous Structural Health Monitoring and Integrated Building Management Platform Using Low-Cost Sensor Fusion and Augmented Reality",
  tagline: "From the sensor on the wall to the app in your hand",
  institution: "FAST NUCES Karachi",
};

export const NAV_LINKS = [
  { href: "#problem", label: "Why" },
  { href: "#system", label: "How it works" },
  { href: "#sensors", label: "Sensors" },
  { href: "#dashboard", label: "Dashboard" },
  { href: "#roadmap", label: "Roadmap" },
  { href: "#team", label: "Team" },
];

/* ----------------------------------------------------------------- problem */

export type Stat = { value: string; label: string };

export const PROBLEM_STATS: Stat[] = [
  {
    value: "27",
    label: "people died when a five-storey building fell in Lyari on 4 July 2025",
  },
  {
    value: "588",
    label: "buildings across Karachi formally declared dangerous at that time",
  },
  { value: "107", label: "of those dangerous buildings are in Lyari alone" },
  {
    value: "4",
    label: "major collapses in Lyari in the past five years",
  },
];

export const GAPS = [
  {
    title: "Raw numbers instead of decisions",
    description:
      "Existing systems output accelerometer traces, frequency spectra and strain values. A building manager is not a structural engineer and cannot act on a spreadsheet. The data has to become a status, an action and a timeframe.",
  },
  {
    title: "One measurement at a time",
    description:
      "Most published systems watch a single quantity, usually vibration or cracks. Buildings fail through several slow processes acting together, and those only make sense when they are read together over months.",
  },
  {
    title: "No pathway to the people inside",
    description:
      "No low-cost system connects structural readings to the management, the maintenance staff and the residents. Lyari is exactly this failure: the information existed at the authority level and never reached the building.",
  },
];

/* ---------------------------------------------------------------- pipeline */

export type Module = {
  step: string;
  title: string;
  hardware: string;
  description: string;
};

export const MODULES: Module[] = [
  {
    step: "01",
    title: "Sensor nodes and acquisition",
    hardware: "ESP32, ESP32-CAM, LiDAR",
    description:
      "Low-power nodes are fixed to columns, walls, risers and tanks. Each one wakes on a schedule, takes its reading, sends it over the local network and goes back to deep sleep, which is what makes months of battery life possible.",
  },
  {
    step: "02",
    title: "On-site gateway",
    hardware: "Raspberry Pi",
    description:
      "One gateway per building collects all node traffic, drops corrupt packets, timestamps every reading, and buffers locally whenever the internet goes down. When the link returns it uploads the backlog.",
  },
  {
    step: "03",
    title: "Cloud analytics and risk engine",
    hardware: "Time series database",
    description:
      "Readings are validated, stored against each sensor's learned baseline, then run through threshold rules, trend fitting and anomaly detection at the same time. The three scores fuse into one health index and five states.",
  },
  {
    step: "04",
    title: "Wall crack detection model",
    hardware: "Segmentation network",
    description:
      "A deep learning model outlines the crack in each camera image, post-processing measures its width in pixels, and the laser distance to that surface converts the figure into millimetres.",
  },
  {
    step: "05",
    title: "Augmented reality view",
    hardware: "Ordinary smartphone",
    description:
      "The camera and laser nodes together give a measured model of the room, so every reading can be anchored to the surface it came from and read back through the phone camera on site.",
  },
  {
    step: "06",
    title: "Multi-role app and alerting",
    hardware: "Web and mobile",
    description:
      "One application with three role-based views for management, the site team and residents, with critical alerts pushed straight to whoever is on call.",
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
      "A camera fixed in front of a column, a joint or a crack, photographing the same spot on a schedule so today's image can be compared with last month's.",
    phase: "Phase 1",
  },
  {
    name: "Laser distance",
    hardware: "LiDAR time of flight node",
    description:
      "Millimetre distances to walls, columns and ceilings. Room geometry that can be measured again later to see what has moved.",
    phase: "Phase 1",
  },
  {
    name: "Vibration",
    hardware: "MEMS accelerometer node",
    description:
      "How the building moves and how quickly it settles. A shift in natural frequency is a well established early damage sign and shows up long before anything is visible.",
    phase: "Phase 2",
  },
  {
    name: "Tilt",
    hardware: "MEMS inclinometer node",
    description:
      "Differential settlement tracked to a hundredth of a degree, following low-cost inclinometer designs already validated against commercial instruments.",
    phase: "Phase 2",
  },
  {
    name: "Crack width",
    hardware: "Camera and LiDAR fused",
    description:
      "The model extracts the crack from the image, and the laser distance supplies the physical scale that converts pixels into millimetres.",
    phase: "Phase 2",
  },
  {
    name: "Ultrasonic pulse velocity",
    hardware: "Handheld survey",
    description:
      "Pulse speed through concrete, which indicates internal voids and material quality. Survey readings are entered into the same database.",
    phase: "Optional",
  },
  {
    name: "Water and drainage",
    hardware: "Level and flow node",
    description:
      "Sump levels, tank levels and riser flow, so a blockage is caught while it is still just a blockage.",
    phase: "Optional",
  },
  {
    name: "Power",
    hardware: "Current clamp node",
    description:
      "Current clamp readings per distribution board. An unusual draw usually means a failing motor or a fault worth a look.",
    phase: "Optional",
  },
];

export type HardwareItem = { device: string; role: string; phase: string };

export const HARDWARE: HardwareItem[] = [
  {
    device: "ESP32 DevKit boards",
    role: "Core microcontroller for all sensor nodes",
    phase: "1",
  },
  {
    device: "ESP32-CAM modules",
    role: "Scheduled imaging of columns, joints and cracks",
    phase: "1",
  },
  {
    device: "LiDAR ToF sensors, VL53L1X or TF-Luna class",
    role: "Millimetre room geometry and crack width scale",
    phase: "1",
  },
  {
    device: "Raspberry Pi 4 or 5, with storage",
    role: "Per-building site gateway with local buffering",
    phase: "1",
  },
  {
    device: "MEMS accelerometers, ADXL345 or ADXL355 class",
    role: "Vibration and natural frequency monitoring",
    phase: "2",
  },
  {
    device: "MEMS inclinometers and IMU modules",
    role: "Tilt and differential settlement tracking",
    phase: "2",
  },
  {
    device: "Batteries, enclosures, mounting hardware",
    role: "Long-term unattended node deployment",
    phase: "1 to 2",
  },
  {
    device: "Ultrasonic pulse velocity tester, shared",
    role: "Handheld concrete quality surveys",
    phase: "Optional",
  },
  {
    device: "Water level and flow sensors",
    role: "Sump, tank and riser monitoring",
    phase: "Optional",
  },
  {
    device: "Non-invasive current clamp sensors",
    role: "Distribution board load monitoring",
    phase: "Optional",
  },
];

/* ---------------------------------------------------------------------- ar */

export const AR = {
  eyebrow: "Phase 1",
  title: "Hold up a phone and the readings stay where they belong.",
  body: [
    "The Phase 1 camera and laser nodes together produce a measured model of the room, which means every reading in the database can be anchored to the physical spot it came from.",
    "A technician walks up to a column, holds up the phone, and the crack in front of them carries its own history: how wide it was in March, how wide it is now, and what the last inspector wrote down.",
  ],
  points: [
    "Sensor nodes appear on the wall they are actually fixed to",
    "Cracks and joints keep their measurement history in place",
    "Published AR work for this needs a headset, ours runs on an ordinary phone",
    "Nothing has to be found twice, because no reading is separated from its place",
  ],
};

/* ------------------------------------------------------------- crack model */

export const CRACK_MODEL = {
  title: "The one measurement that needs a trained model.",
  body: [
    "Crack width is the only reading in the suite that cannot be taken directly off a sensor. We follow the encoder and decoder segmentation approach, because pixel-level output is what a width measurement needs.",
    "A hairline crack can be one or two pixels wide, so skip connections carry fine spatial detail from each encoder block across to its matching decoder block. Without them the crack disappears in the downsampling.",
  ],
  steps: [
    {
      title: "Input",
      description: "A 224 by 224 patch cut from the ESP32-CAM image.",
    },
    {
      title: "Encoder and bottleneck",
      description:
        "Convolutional blocks of 64, 128 and 256 filters downsample the patch, with a 512-filter bottleneck at the lowest resolution.",
    },
    {
      title: "Decoder and mask",
      description:
        "The decoder upsamples back to full resolution, and a 1 by 1 convolution with a sigmoid produces a binary crack mask.",
    },
    {
      title: "Pixels into millimetres",
      description:
        "Post-processing extracts the crack skeleton and measures the perpendicular width, then the LiDAR distance to that surface supplies the scale.",
    },
  ],
  training:
    "Training starts on public concrete crack datasets and is then fine-tuned on images from our own instrumented column, where the camera position, lighting and wall surface are fixed and known.",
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
  { label: "Widest crack", value: "0.41 mm" },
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
      "Every building in a portfolio list, each with its health index and open alerts",
      "Plain-language reports, ready to hand to a structural engineer",
      "Staff records, shifts and who is responsible for what",
      "Room and apartment allocation, with the history of who was where",
    ],
  },
  {
    name: "Site team",
    who: "Technicians, guards and cleaners",
    points: [
      "Today's jobs in order, marked on the floor plan",
      "A short checklist that closes each job and proves it was done",
      "The node that needs a battery and the panel that needs a look",
      "Critical alerts pushed straight to whoever is on call",
    ],
  },
  {
    name: "Residents",
    who: "The people who actually live there",
    points: [
      "Their own apartment: documents, bills and notices in one place",
      "One-tap service requests for a plumber, an electrician or a cleaner",
      "A straight answer when they ask whether the building is safe",
      "No group chat, and nothing that depends on someone forwarding it",
    ],
  },
];

/* ------------------------------------------------------------------ vision */

export type VisionItem = { title: string; description: string };

export const VISION: VisionItem[] = [
  {
    title: "One building, then a portfolio",
    description:
      "The first deployment watches one instrumented structure. The same gateway and the same database should carry a second building, then a street of them, without anything being rebuilt.",
  },
  {
    title: "Prevention instead of repair",
    description:
      "A crack measured every day for a year tells you when to act. The system should say what is likely to need money in six months, while there is still time to plan for it.",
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
    name: "Groundwork",
    when: "Month 2",
    description:
      "Literature survey of low-cost IoT structural health monitoring, vision-based crack measurement and AR inspection. The sensing suite is finalised and Phase 1 hardware is procured.",
    deliverable: "ESP32-CAM, LiDAR and gateway in hand",
    tier: "committed",
  },
  {
    name: "Phase 1: see the building",
    when: "Month 4",
    description:
      "Camera and LiDAR nodes running on one instrumented column, the gateway collecting on site, and the AR proof of concept pinning readings to their physical location.",
    deliverable: "Demo: point a phone at a column and read it",
    tier: "committed",
  },
  {
    name: "Phase 2: measure it",
    when: "Month 6",
    description:
      "Vibration, tilt and crack width sensing added on the same gateway, the first trained version of the crack segmentation model, and cloud ingestion with threshold rules and the alert path wired into the management dashboard.",
    deliverable: "Demo: an alert fires from sensor to screen",
    tier: "committed",
  },
  {
    name: "Phase 3: explain it",
    when: "Month 8",
    description:
      "Health index and trend projections computed over the collected history, risk scoring per subsystem, the crack model fine-tuned on our own site images, and the mobile app with all three role views.",
    deliverable: "Demo: a generated risk report and a service request",
    tier: "planned",
  },
  {
    name: "Validation and reporting",
    when: "Month 10",
    description:
      "End-to-end testing of the complete pipeline on the instrumented structure, then final reporting.",
    deliverable: "Demo: the whole chain running unattended",
    tier: "planned",
  },
  {
    name: "Optional modules",
    when: "As time allows",
    description:
      "Ultrasonic pulse velocity surveys, drainage and power monitoring, and support for more than one building.",
    deliverable: "Not guaranteed. Depends on procurement and time.",
    tier: "optional",
  },
];

export const ROADMAP_UPDATED = "Proposal submitted 25 Aug 2026 · currently in Month 1";

/* -------------------------------------------------------------------- team */

export type Member = { name: string; roll: string };

export const TEAM: Member[] = [
  { name: "Hadi Abbas", roll: "23K-0927" },
  { name: "Saad Hussain", roll: "23K-0705" },
  { name: "Ayan", roll: "23I-0124" },
];

export const SUPERVISOR = { name: "Dr. Farrukh Shahid", role: "Supervisor" };

/* -------------------------------------------------------------- references */

export type Reference = { n: number; text: string; href: string };

export const REFERENCES: Reference[] = [
  {
    n: 1,
    text: "“At least 10 dead, 9 injured as five-storey building collapses in Karachi's Lyari,” DAWN.COM, 4 Jul. 2025.",
    href: "https://www.dawn.com/news/1922050",
  },
  {
    n: 2,
    text: "“Death toll hits 27 in Karachi's Lyari building collapse as rescue efforts continue on day three,” Geo News, 6 Jul. 2025.",
    href: "https://www.geo.tv/latest/612606",
  },
  {
    n: 3,
    text: "D. Abruzzese et al., “IoT sensors for modern structural health monitoring. A new frontier,” Procedia Structural Integrity, vol. 37, pp. 289–296, 2022.",
    href: "https://doi.org/10.1016/j.prostr.2022.01.087",
  },
  {
    n: 4,
    text: "F. Di Nuzzo, D. Brunelli, T. Polonelli and L. Benini, “Structural Health Monitoring System With Narrowband IoT and MEMS Sensors,” IEEE Sensors Journal, vol. 21, no. 14, pp. 16371–16380, 2021.",
    href: "https://doi.org/10.1109/JSEN.2021.3075093",
  },
  {
    n: 5,
    text: "S. Komarizadehasl et al., “A Novel Wireless Low-Cost Inclinometer Made from Combining the Measurements of Multiple MEMS Gyroscopes and Accelerometers,” Sensors, vol. 22, no. 15, art. 5605, 2022.",
    href: "https://doi.org/10.3390/s22155605",
  },
  {
    n: 6,
    text: "B. Kim and S. Cho, “Automated Vision-Based Detection of Cracks on Concrete Surfaces Using a Deep Learning Technique,” Sensors, vol. 18, no. 10, art. 3452, 2018.",
    href: "https://doi.org/10.3390/s18103452",
  },
  {
    n: 7,
    text: "Z. Zhang, Z. Shen, J. Liu, J. Shu and H. Zhang, “A Binocular Vision-Based Crack Detection and Measurement Method Incorporating Semantic Segmentation,” Sensors, vol. 24, no. 1, art. 3, 2024.",
    href: "https://doi.org/10.3390/s24010003",
  },
  {
    n: 8,
    text: "E. Carter, M. Sakr and A. Sadhu, “Augmented Reality-Based Real-Time Visualization for Structural Modal Identification,” Sensors, vol. 24, no. 5, art. 1609, 2024.",
    href: "https://doi.org/10.3390/s24051609",
  },
];
