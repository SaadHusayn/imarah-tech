/**
 * Public landing page (/) — what Imarah.Tech is, in the imarah.tech brand (palette + News Cycle / Inter).
 * Static server component: no auth, no API calls.
 */
import {
  ArrowRight,
  BarChart3,
  Bell,
  Boxes,
  CalendarCheck,
  ClipboardList,
  HardHat,
  Package,
  ScanFace,
  ShieldCheck,
  Users,
  Wallet,
} from "lucide-react";
import Link from "next/link";

import { ThemeToggle } from "@/components/theme-toggle";

const NAV = [
  { href: "#features", label: "Features" },
  { href: "#cameras", label: "Cameras" },
  { href: "#roles", label: "Roles" },
  { href: "#modules", label: "Modules" },
  { href: "#team", label: "Team" },
];

const PROBLEMS = [
  {
    title: "Paper registers and spreadsheets",
    body: "Attendance, wages, deliveries and contractor payments live in notebooks and files on one person's laptop. Nobody sees the whole site at once.",
  },
  {
    title: "Numbers that never meet",
    body: "Labour, materials and contracts are tracked apart, so the real cost of a project against its budget is only known when it is too late to act.",
  },
  {
    title: "Safety checked by eye",
    body: "Helmets and vests are checked when someone remembers to. A missing helmet is noticed after the accident, not before it.",
  },
];

const FEATURES = [
  { icon: Users, title: "Workers & contractors", body: "Worker profiles with wage history, assignments to projects, contractor firms, contracts and payments." },
  { icon: CalendarCheck, title: "Attendance", body: "Daily sheet per project — marked by the site manager or filled in by the face-recognition station, with flags for anything odd." },
  { icon: Wallet, title: "Payroll records", body: "Pay runs built from attendance, overtime, advances and deductions; payslip PDFs. Records only — no money moves." },
  { icon: Boxes, title: "Materials ledger", body: "Receipts, consumption, transfers and returns per site; live balance, cost, plan vs actual and low-stock alerts." },
  { icon: ShieldCheck, title: "Insurance", body: "Project and worker policies with expiry warnings, so nobody works uninsured without the office knowing." },
  { icon: ClipboardList, title: "Progress & daily reports", body: "Milestones and tasks with progress against plan; daily site reports prefilled from the day's records." },
  { icon: HardHat, title: "Safety", body: "Violations from the camera or reported by hand, incidents, acknowledgement and resolution, compliance rate." },
  { icon: BarChart3, title: "Dashboards & reports", body: "A dashboard per role and nine reports (attendance, payroll, ledgers, stock, progress, project summary) as PDF or CSV." },
  { icon: Bell, title: "Notifications", body: "Low stock, expiring insurance, overdue tasks, missing daily reports, offline cameras and new violations — in the bell." },
];

const CAMERAS = [
  {
    icon: ScanFace,
    title: "Face attendance",
    where: "At the gate",
    body: "Workers look at the laptop camera when they arrive and leave. Three matching frames confirm a check-in; strangers and two-faces-at-once are refused. Only workers who gave consent are enrolled.",
    by: "Model: InsightFace, by Ayaan",
  },
  {
    icon: HardHat,
    title: "Safety gear",
    where: "Inside the site",
    body: "A camera watches the work area for missing helmets and hi-vis vests. A violation is raised only after five seconds without the gear, with a snapshot and — if the face is known — the worker's name.",
    by: "Model: YOLOv8, by Hadi",
  },
  {
    icon: Package,
    title: "Materials tracking",
    where: "At the store",
    body: "Draw a zone around the cement store. Every bag gets a number; when bags leave the zone, the site manager is asked to confirm the consumption. The camera suggests — people decide.",
    by: "Models: YOLO11 + OWLv2 + CLIP, by Hadi",
  },
];

const ROLES = [
  { name: "Organisation admin", body: "Everything, including money: projects, budgets, payroll, contracts, users and settings." },
  { name: "Site manager", body: "Daily work on their own projects: attendance, materials, progress, daily reports, safety — from a phone." },
  { name: "Contractor", body: "Only their own crew and contracts: who is on site today, balance due, their crew's violations." },
  { name: "Viewer", body: "Progress and safety for a client or authority — totals without names, no money." },
];

const MODULES = [
  { n: "01", title: "Building health assessment", body: "Photos of walls go through a crack-detection model and a vision-language model writes the inspection report.", status: "In progress" },
  { n: "02", title: "Construction site management", body: "This application: workforce, attendance, payroll records, materials, insurance, progress, safety and reports, with three camera models.", status: "Working" },
  { n: "03", title: "Building monitoring", body: "IoT sensor nodes and weather data watch a finished building over months.", status: "FYP-II" },
  { n: "04", title: "Urbanisation analysis", body: "Satellite and geospatial data show how a city's built-up area changes.", status: "FYP-II" },
];

const TEAM = [
  { name: "Saad Hussain", role: "Web app, backend, database, dashboards" },
  { name: "Hadi Abbas", role: "Computer vision: safety gear, materials, crack detection" },
  { name: "Ayaan Moeen", role: "Face attendance, data, reports, IoT" },
];

function Container({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`mx-auto w-full max-w-[1120px] px-[clamp(16px,5vw,64px)] ${className}`}>{children}</div>;
}

function Eyebrow({ children, dark = false }: { children: React.ReactNode; dark?: boolean }) {
  return (
    <p
      className={`mb-3.5 flex items-center gap-2.5 text-[11px] font-medium tracking-[0.15em] uppercase ${
        dark ? "text-ice" : "text-bronze-text dark:text-bronze"
      }`}
    >
      <span aria-hidden className={`size-[7px] flex-none ${dark ? "bg-ice" : "bg-bronze"}`} />
      {children}
    </p>
  );
}

function SectionHeading({ eyebrow, title, children }: { eyebrow: string; title: string; children?: React.ReactNode }) {
  return (
    <header className="mb-9 max-w-[56ch]">
      <Eyebrow>{eyebrow}</Eyebrow>
      <h2 className="font-display text-[clamp(26px,4vw,38px)] leading-[1.15] font-bold">{title}</h2>
      {children ? <p className="text-muted-foreground mt-3 text-base leading-relaxed">{children}</p> : null}
    </header>
  );
}

function Wordmark({ className = "" }: { className?: string }) {
  return (
    <span className={`font-display text-xl font-bold tracking-[0.01em] ${className}`}>
      imarah<span className="font-normal opacity-65">.tech</span>
    </span>
  );
}

/** A still of the dashboard, drawn in HTML (no screenshot to go stale). */
function DashboardStill() {
  const tiles = [
    { label: "On site today", value: "24", sub: "of 40 workers" },
    { label: "Spent", value: "Rs 13.3 M", sub: "of 75 M budget" },
    { label: "Open violations", value: "3", sub: "last 30 days" },
    { label: "Low stock", value: "2", sub: "materials" },
  ];
  const bars = [62, 70, 58, 74, 80, 66, 60];
  return (
    <div aria-hidden className="bg-card rounded-xl border p-4 shadow-[0_18px_40px_-24px_rgb(27_58_75/0.45)]">
      <div className="mb-3 flex items-center justify-between">
        <p className="text-sm font-medium">Tower A · today</p>
        <span className="bg-bronze-wash text-bronze-text rounded px-2 py-0.5 text-[11px] font-medium">Ahead of plan</span>
      </div>
      <div className="grid grid-cols-2 gap-2">
        {tiles.map((t) => (
          <div key={t.label} className="bg-background rounded-lg border p-2.5">
            <p className="text-muted-foreground text-[11px]">{t.label}</p>
            <p className="text-lg font-medium tabular-nums">{t.value}</p>
            <p className="text-muted-foreground text-[11px]">{t.sub}</p>
          </div>
        ))}
      </div>
      <p className="text-muted-foreground mt-3 mb-1 text-[11px]">Workers on site, last 7 days</p>
      <div className="flex h-20 items-end gap-1.5">
        {bars.map((h, i) => (
          <div key={i} className="bg-blue/80 flex-1 rounded-t" style={{ height: `${h}%` }} />
        ))}
      </div>
    </div>
  );
}

export function Landing() {
  return (
    <div className="flex min-h-svh flex-col">
      <header className="bg-slate sticky top-0 z-20">
        <Container className="flex h-15 items-center justify-between gap-4">
          <Link href="/" className="text-bone no-underline hover:no-underline">
            <Wordmark />
          </Link>
          <nav aria-label="Sections" className="hidden gap-5 lg:flex">
            {NAV.map((n) => (
              <a key={n.href} href={n.href} className="text-sm text-[#c6d4dc] hover:text-white">
                {n.label}
              </a>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            <Link href="/login" className="rounded-md px-3 py-2 text-sm text-[#c6d4dc] hover:text-white">
              Log in
            </Link>
            <Link href="/signup" className="bg-blue rounded-md px-4 py-2 text-sm font-medium text-white hover:bg-[#276a88]">
              Get started
            </Link>
          </div>
        </Container>
      </header>

      <main className="flex-1">
        {/* hero */}
        <section className="hero-grid relative overflow-hidden border-b">
          <Container className="relative grid items-center gap-10 pt-12 pb-12 md:grid-cols-[1.1fr_0.9fr] md:pt-20 md:pb-20">
            <div>
              <Eyebrow>Final year project · FAST NUCES Karachi</Eyebrow>
              <h1 className="max-w-[17ch] text-[clamp(38px,6.6vw,64px)] leading-[1.06]">
                Run the construction site from one screen.
              </h1>
              <p className="text-muted-foreground mt-5 max-w-[50ch] text-[clamp(16px,1.6vw,18px)] leading-relaxed">
                Imarah.Tech replaces the attendance register, the wage notebook and the stock spreadsheet with one app for the
                office and the site — and puts cameras to work at the gate, on the floor and in the store.
              </p>
              <div className="mt-7 flex flex-wrap gap-2.5">
                <Link
                  href="/signup"
                  className="bg-blue inline-flex items-center gap-2 rounded-[7px] px-5 py-2.5 text-white hover:bg-[#276a88]"
                >
                  Create your company <ArrowRight className="size-4" />
                </Link>
                <a href="#features" className="border-input text-foreground rounded-[7px] border px-5 py-2.5 hover:border-current">
                  See what it does
                </a>
              </div>
              <p className="text-muted-foreground mt-5 text-xs tabular-nums">
                4 roles · 9 reports · 3 camera models · works on a phone
              </p>
            </div>
            <DashboardStill />
          </Container>
        </section>

        {/* problem */}
        <section className="border-b py-16 md:py-20">
          <Container>
            <SectionHeading eyebrow="Why" title="Most sites are still run from paper.">
              Developers, builders and contractors keep the most important numbers of a project in places nobody else can see.
            </SectionHeading>
            <div className="grid gap-4 md:grid-cols-3">
              {PROBLEMS.map((p) => (
                <article key={p.title} className="bg-card rounded-xl border p-5">
                  <h3 className="font-display mb-2 text-[19px] leading-tight font-bold">{p.title}</h3>
                  <p className="text-muted-foreground text-sm leading-relaxed">{p.body}</p>
                </article>
              ))}
            </div>
          </Container>
        </section>

        {/* features */}
        <section id="features" className="scroll-mt-16 border-b py-16 md:py-20">
          <Container>
            <SectionHeading eyebrow="What it does" title="Everything a site office keeps track of.">
              One multi-company web app (installable on phones). Each company sees only its own data.
            </SectionHeading>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {FEATURES.map(({ icon: Icon, title, body }) => (
                <article key={title} className="bg-card rounded-xl border p-5">
                  <span className="bg-ice/60 text-slate dark:bg-accent dark:text-primary mb-3 inline-flex size-9 items-center justify-center rounded-lg">
                    <Icon className="size-5" />
                  </span>
                  <h3 className="mb-1.5 font-medium">{title}</h3>
                  <p className="text-muted-foreground text-sm leading-relaxed">{body}</p>
                </article>
              ))}
            </div>
          </Container>
        </section>

        {/* cameras */}
        <section id="cameras" className="bg-slate scroll-mt-16 py-16 text-[#dbe5ea] md:py-20">
          <Container>
            <header className="mb-9 max-w-[56ch]">
              <Eyebrow dark>Computer vision</Eyebrow>
              <h2 className="font-display text-bone text-[clamp(26px,4vw,38px)] leading-[1.15] font-bold">
                Three cameras, one laptop on site.
              </h2>
              <p className="mt-3 leading-relaxed text-[#c6d4dc]">
                A small station service runs the models on the site laptop and sends only results to the server. Faces stay on
                the laptop; if the internet drops, events wait and are sent later.
              </p>
            </header>
            <div className="grid gap-4 md:grid-cols-3">
              {CAMERAS.map(({ icon: Icon, title, where, body, by }) => (
                <article key={title} className="rounded-xl border border-white/10 bg-white/[0.04] p-5">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <span className="text-ice inline-flex size-9 items-center justify-center rounded-lg bg-white/10">
                      <Icon className="size-5" />
                    </span>
                    <span className="text-ice text-[11px] tracking-[0.12em] uppercase">{where}</span>
                  </div>
                  <h3 className="font-display text-bone mb-2 text-[20px] font-bold">{title}</h3>
                  <p className="text-sm leading-relaxed">{body}</p>
                  <p className="mt-3 text-xs text-[#9fb4c0]">{by}</p>
                </article>
              ))}
            </div>
          </Container>
        </section>

        {/* roles */}
        <section id="roles" className="scroll-mt-16 border-b py-16 md:py-20">
          <Container>
            <SectionHeading eyebrow="Who uses it" title="Each person sees what they need — and nothing more." />
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {ROLES.map((r) => (
                <article key={r.name} className="bg-card rounded-xl border p-5">
                  <h3 className="font-display mb-2 text-[19px] font-bold">{r.name}</h3>
                  <p className="text-muted-foreground text-sm leading-relaxed">{r.body}</p>
                </article>
              ))}
            </div>
          </Container>
        </section>

        {/* modules */}
        <section id="modules" className="scroll-mt-16 border-b py-16 md:py-20">
          <Container>
            <SectionHeading eyebrow="The ecosystem" title="Part of a smart-building platform.">
              Imarah.Tech is built one module at a time. Construction site management is the one you can use today.
            </SectionHeading>
            <ol className="divide-border bg-card divide-y rounded-xl border">
              {MODULES.map((m) => (
                <li key={m.n} className="grid gap-2 p-5 sm:grid-cols-[3rem_1fr_auto] sm:items-baseline">
                  <span className="text-bronze-text dark:text-bronze font-medium tabular-nums">{m.n}</span>
                  <div>
                    <h3 className="font-display text-[19px] font-bold">{m.title}</h3>
                    <p className="text-muted-foreground mt-1 text-sm leading-relaxed">{m.body}</p>
                  </div>
                  <span
                    className={`w-fit rounded px-2 py-0.5 text-xs font-medium ${
                      m.status === "Working"
                        ? "bg-[#e4f2e9] text-[#1b6b3d]"
                        : m.status === "In progress"
                          ? "bg-bronze-wash text-bronze-text"
                          : "bg-muted text-muted-foreground"
                    }`}
                  >
                    {m.status}
                  </span>
                </li>
              ))}
            </ol>
          </Container>
        </section>

        {/* team */}
        <section id="team" className="scroll-mt-16 py-16 md:py-20">
          <Container>
            <SectionHeading eyebrow="Team" title="Built by three students.">
              BS Computer Science, FAST NUCES Karachi · Supervisor: Dr. Farrukh Shahid
            </SectionHeading>
            <div className="grid gap-4 sm:grid-cols-3">
              {TEAM.map((m) => (
                <article key={m.name} className="bg-card rounded-xl border p-5">
                  <p className="font-display text-[20px] font-bold">{m.name}</p>
                  <p className="text-muted-foreground mt-1 text-sm">{m.role}</p>
                </article>
              ))}
            </div>
            <div className="bg-card mt-10 flex flex-wrap items-center justify-between gap-4 rounded-xl border p-6">
              <div>
                <p className="font-display text-[22px] font-bold">Try it with your own site.</p>
                <p className="text-muted-foreground text-sm">Register a company, add a project and your workers — it takes a few minutes.</p>
              </div>
              <div className="flex gap-2.5">
                <Link href="/login" className="border-input rounded-[7px] border px-5 py-2.5 hover:border-current">
                  Log in
                </Link>
                <Link href="/signup" className="bg-blue rounded-[7px] px-5 py-2.5 text-white hover:bg-[#276a88]">
                  Get started
                </Link>
              </div>
            </div>
          </Container>
        </section>
      </main>

      <footer className="bg-slate pt-10 pb-8 text-sm text-[#c6d4dc]">
        <Container className="flex flex-wrap items-start justify-between gap-6">
          <div>
            <Wordmark className="text-bone text-[22px]" />
            <p className="mt-2 max-w-[42ch]">Smart building ecosystem — construction site management, building health and more.</p>
            <p className="mt-1.5">Final year project · Department of Computer Science · FAST NUCES Karachi</p>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/login" className="text-ice hover:text-white">
              Log in
            </Link>
            <Link href="/signup" className="text-ice hover:text-white">
              Get started
            </Link>
            <ThemeToggle />
          </div>
        </Container>
      </footer>
    </div>
  );
}
