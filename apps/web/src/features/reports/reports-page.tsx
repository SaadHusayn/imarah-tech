"use client";

import { FileDown, Loader2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useContractors } from "@/features/contractors/api";
import { useRuns } from "@/features/payroll/api";
import { useProjectOptions } from "@/features/projects/api";
import {
  reportUrl,
  useAttendanceReport,
  useInsuranceReport,
  useLedgerReport,
  useMaterialsReport,
  usePayrollReport,
  useProgressReport,
  useProjectSummary,
  useSafetyReport,
} from "@/features/reports/api";
import { ProgressTrend } from "@/features/reports/charts";
import { downloadFile, errorMessage } from "@/lib/api/client";
import type { Role } from "@/lib/auth/store";
import { useAuth } from "@/lib/auth/store";
import { todayISO } from "@/lib/forms";
import { formatDate, formatDateTime, formatMoney } from "@/lib/format";
import { CONTRACT_STATUS, POLICY_STATUS, POLICY_TYPE, TRADE, VIOLATION_STATUS, VIOLATION_TYPE } from "@/lib/labels";
import { cn } from "@/lib/utils";

type Key = "attendance" | "payroll" | "payslip" | "ledger" | "materials" | "progress" | "safety" | "insurance" | "summary";
type Fmt = "csv" | "pdf";

const ALL: Role[] = ["org_admin", "site_manager", "contractor", "viewer"];
const MGR: Role[] = ["org_admin", "site_manager"];

const REPORTS: { key: Key; code: string; title: string; body: string; roles: Role[]; formats: Fmt[] }[] = [
  { key: "attendance", code: "R1", title: "Attendance sheet", body: "Worker × day grid with totals and man-days.", roles: ALL, formats: ["csv"] },
  { key: "payroll", code: "R2", title: "Payroll summary", body: "One pay run: every worker's earnings and net pay.", roles: ["org_admin", "site_manager", "contractor"], formats: ["csv", "pdf"] },
  { key: "payslip", code: "R3", title: "Payslips", body: "Per-worker payslip PDFs, from the pay run.", roles: ["org_admin", "site_manager", "contractor"], formats: [] },
  { key: "ledger", code: "R4", title: "Contractor ledger", body: "Contracts, payments made and balance due.", roles: ["org_admin", "site_manager", "contractor"], formats: ["csv"] },
  { key: "materials", code: "R5", title: "Material stock & consumption", body: "Movements in the period and stock now.", roles: ["org_admin", "site_manager", "viewer"], formats: ["csv"] },
  { key: "progress", code: "R6", title: "Progress report", body: "Milestones, updates and progress vs plan.", roles: ALL, formats: ["pdf"] },
  { key: "safety", code: "R7", title: "Safety report", body: "Violations, compliance and incidents.", roles: ALL, formats: ["csv"] },
  { key: "insurance", code: "R8", title: "Insurance status", body: "Policies by status and uninsured workers.", roles: MGR, formats: ["csv"] },
  { key: "summary", code: "R9", title: "Project summary", body: "One-page overview: progress, cost, workforce, safety.", roles: MGR, formats: ["pdf"] },
];

const NEEDS_PROJECT: Key[] = ["attendance", "payroll", "payslip", "materials", "progress", "safety", "summary"];
const NEEDS_RANGE: Key[] = ["attendance", "materials", "progress", "safety"];

function daysAgo(n: number): string {
  const d = new Date(`${todayISO()}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() - n);
  return d.toISOString().slice(0, 10);
}

export function ReportsPage() {
  const role = useAuth((s) => s.user?.role) ?? "viewer";
  const available = REPORTS.filter((r) => r.roles.includes(role));
  const [key, setKey] = useState<Key>(available[0]?.key ?? "attendance");
  const projects = useProjectOptions();
  const [projectId, setProjectId] = useState("");
  const [from, setFrom] = useState(daysAgo(13));
  const [to, setTo] = useState(todayISO());
  const [contractorId, setContractorId] = useState("");
  const [policyStatus, setPolicyStatus] = useState("");
  const [runId, setRunId] = useState("");
  const [busy, setBusy] = useState<Fmt | null>(null);

  const report = REPORTS.find((r) => r.key === key)!;
  const pid = projectId || projects.data?.items[0]?.id || "";
  const ready = !NEEDS_PROJECT.includes(key) || !!pid;
  const contractors = useContractors({ pageSize: 100 }, role === "org_admin" || role === "site_manager");
  const runs = useRuns(pid);
  const run = runId || runs.data?.[0]?.id || "";

  const query: Record<string, string | undefined> = {
    attendance: { project_id: pid, from, to, contractor_id: contractorId || undefined },
    payroll: {},
    payslip: {},
    ledger: { project_id: projectId || undefined, contractor_id: contractorId || undefined },
    materials: { project_id: pid, from, to },
    progress: { project_id: pid, from, to },
    safety: { project_id: pid, from, to },
    insurance: { project_id: projectId || undefined, status: policyStatus || undefined },
    summary: {},
  }[key] as Record<string, string | undefined>;
  const path =
    key === "payroll"
      ? `payroll/${run}`
      : key === "summary"
        ? `project-summary/${pid}`
        : key === "ledger"
          ? "contractor-ledger"
          : key;

  async function download(fmt: Fmt) {
    setBusy(fmt);
    try {
      await downloadFile(reportUrl(path, { ...query, format: fmt }), `${key}.${fmt}`);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <PageHeader title="Reports" description="Pick a report, set filters, preview it here and download it." />
      <div className="grid gap-6 lg:grid-cols-[16rem_1fr]">
        <nav className="flex gap-2 overflow-x-auto pb-1 lg:flex-col lg:overflow-visible" aria-label="Reports">
          {available.map((r) => (
            <button
              key={r.key}
              type="button"
              onClick={() => setKey(r.key)}
              className={cn(
                "min-w-48 rounded-lg border px-3 py-2 text-left transition-colors lg:min-w-0",
                r.key === key ? "border-primary bg-muted" : "hover:bg-muted/60",
              )}
            >
              <span className="flex items-center gap-2 text-sm font-medium">
                <span className="text-muted-foreground text-xs tabular-nums">{r.code}</span> {r.title}
              </span>
              <span className="text-muted-foreground block text-xs">{r.body}</span>
            </button>
          ))}
        </nav>

        <div className="grid min-w-0 content-start gap-4">
          <Card>
            <CardContent className="flex flex-wrap items-end gap-3">
              {key !== "ledger" && key !== "insurance" ? (
                <FormField label="Project" htmlFor="r_project" className="min-w-52 flex-1">
                  <NativeSelect id="r_project" value={pid} onChange={(e) => setProjectId(e.target.value)}>
                    {(projects.data?.items ?? []).map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.code} · {p.name}
                      </option>
                    ))}
                  </NativeSelect>
                </FormField>
              ) : (
                <FormField label="Project" htmlFor="r_project_any" className="min-w-52 flex-1">
                  <NativeSelect id="r_project_any" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                    <option value="">All projects</option>
                    {(projects.data?.items ?? []).map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.code} · {p.name}
                      </option>
                    ))}
                  </NativeSelect>
                </FormField>
              )}
              {NEEDS_RANGE.includes(key) ? (
                <>
                  <FormField label="From" htmlFor="r_from">
                    <Input id="r_from" type="date" value={from} max={to} onChange={(e) => setFrom(e.target.value)} />
                  </FormField>
                  <FormField label="To" htmlFor="r_to">
                    <Input id="r_to" type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} />
                  </FormField>
                </>
              ) : null}
              {(key === "attendance" || key === "ledger") && contractors.data ? (
                <FormField label="Contractor" htmlFor="r_contractor" className="min-w-44">
                  <NativeSelect id="r_contractor" value={contractorId} onChange={(e) => setContractorId(e.target.value)}>
                    <option value="">All</option>
                    {contractors.data.items.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.company_name || c.name}
                      </option>
                    ))}
                  </NativeSelect>
                </FormField>
              ) : null}
              {key === "insurance" ? (
                <FormField label="Status" htmlFor="r_status" className="min-w-40">
                  <NativeSelect id="r_status" value={policyStatus} onChange={(e) => setPolicyStatus(e.target.value)}>
                    <option value="">Any</option>
                    {Object.entries(POLICY_STATUS).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </NativeSelect>
                </FormField>
              ) : null}
              {key === "payroll" || key === "payslip" ? (
                <FormField label="Pay run" htmlFor="r_run" className="min-w-56">
                  <NativeSelect id="r_run" value={run} onChange={(e) => setRunId(e.target.value)}>
                    {(runs.data ?? []).map((r) => (
                      <option key={r.id} value={r.id}>
                        {formatDate(r.period_start)} – {formatDate(r.period_end)} · {r.contractor_name ?? "Direct"} · {r.status}
                      </option>
                    ))}
                  </NativeSelect>
                </FormField>
              ) : null}
              <div className="ml-auto flex gap-2">
                {report.formats.map((f) => (
                  <Button
                    key={f}
                    variant={f === "pdf" ? "default" : "outline"}
                    disabled={!ready || !!busy || (key === "payroll" && !run)}
                    onClick={() => download(f)}
                  >
                    {busy === f ? <Loader2 className="animate-spin" /> : <FileDown />} {f.toUpperCase()}
                  </Button>
                ))}
              </div>
            </CardContent>
          </Card>

          {!ready ? (
            <p className="text-muted-foreground text-sm">Create a project first.</p>
          ) : key === "attendance" ? (
            <AttendancePreview q={query as Q} />
          ) : key === "payroll" || key === "payslip" ? (
            run ? (
              <PayrollPreview runId={run} payslips={key === "payslip"} projectId={pid} />
            ) : (
              <p className="text-muted-foreground text-sm">No pay runs for this project yet.</p>
            )
          ) : key === "ledger" ? (
            <LedgerPreview q={query} />
          ) : key === "materials" ? (
            <MaterialsPreview q={query as Q} />
          ) : key === "progress" ? (
            <ProgressPreview q={query as Q} />
          ) : key === "safety" ? (
            <SafetyPreview q={query as Q} />
          ) : key === "insurance" ? (
            <InsurancePreview q={query} />
          ) : (
            <SummaryPreview projectId={pid} />
          )}
        </div>
      </div>
    </>
  );
}

type Q = { project_id: string; from: string; to: string; contractor_id?: string };

function Preview({ title, description, children, loading }: { title: string; description?: React.ReactNode; children: React.ReactNode; loading?: boolean }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {title} {loading ? <Loader2 className="text-muted-foreground size-4 animate-spin" /> : null}
        </CardTitle>
        {description ? <CardDescription>{description}</CardDescription> : null}
      </CardHeader>
      <CardContent className="min-w-0 overflow-x-auto">{children}</CardContent>
    </Card>
  );
}

function Totals({ items }: { items: [string, React.ReactNode][] }) {
  return (
    <div className="mb-4 flex flex-wrap gap-x-6 gap-y-2">
      {items.map(([k, v]) => (
        <div key={k}>
          <p className="text-muted-foreground text-xs">{k}</p>
          <p className="text-lg font-semibold tabular-nums">{v}</p>
        </div>
      ))}
    </div>
  );
}

function ErrorNote({ error }: { error: unknown }) {
  return error ? <p className="text-destructive text-sm">{errorMessage(error)}</p> : null;
}

const CODE_STYLE: Record<string, string> = {
  P: "text-foreground",
  H: "text-amber-700 dark:text-amber-400",
  A: "text-destructive",
  L: "text-muted-foreground",
};

function AttendancePreview({ q }: { q: Q }) {
  const { data, error, isFetching } = useAttendanceReport(q, true);
  return (
    <Preview title="Attendance sheet" loading={isFetching} description={data ? `${formatDate(data.start)} – ${formatDate(data.end)}` : undefined}>
      <ErrorNote error={error} />
      {data ? (
        <>
          <Totals
            items={[
              ["Present", data.present],
              ["Half days", data.half_day],
              ["Absent", data.absent],
              ["Leave", data.leave],
              ["Man-days", Number(data.man_days)],
              ["Overtime hrs", Number(data.overtime_hours)],
            ]}
          />
          {data.rows ? (
            data.rows.length ? (
              <Table className="text-xs">
                <TableHeader>
                  <TableRow>
                    <TableHead className="bg-card sticky left-0">Worker</TableHead>
                    {data.days.map((d) => (
                      <TableHead key={d} className="px-1 text-center">
                        {Number(d.slice(8))}
                      </TableHead>
                    ))}
                    <TableHead className="text-right">P</TableHead>
                    <TableHead className="text-right">H</TableHead>
                    <TableHead className="text-right">A</TableHead>
                    <TableHead className="text-right">OT</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.rows.map((r) => (
                    <TableRow key={r.worker_id}>
                      <TableCell className="bg-card sticky left-0">
                        <span className="font-medium">{r.full_name}</span>
                        <span className="text-muted-foreground block">
                          {TRADE[r.trade as keyof typeof TRADE] ?? r.trade} · {r.employer}
                        </span>
                      </TableCell>
                      {r.days.map((c, i) => (
                        <TableCell key={i} className={cn("px-1 text-center font-medium", c ? CODE_STYLE[c] : "text-muted-foreground/40")}>
                          {c ?? "·"}
                        </TableCell>
                      ))}
                      <TableCell className="text-right tabular-nums">{r.present}</TableCell>
                      <TableCell className="text-right tabular-nums">{r.half_day}</TableCell>
                      <TableCell className="text-right tabular-nums">{r.absent}</TableCell>
                      <TableCell className="text-right tabular-nums">{Number(r.overtime_hours)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            ) : (
              <p className="text-muted-foreground text-sm">No attendance in this period.</p>
            )
          ) : (
            <p className="text-muted-foreground text-sm">Viewers see daily totals only; the CSV has one row per day.</p>
          )}
          <p className="text-muted-foreground mt-2 text-xs">P present · H half day · A absent · L leave · · not marked</p>
        </>
      ) : null}
    </Preview>
  );
}

function PayrollPreview({ runId, payslips, projectId }: { runId: string; payslips: boolean; projectId: string }) {
  const { data, error, isFetching } = usePayrollReport(runId, true);
  return (
    <Preview
      title={payslips ? "Payslips" : "Payroll summary"}
      loading={isFetching}
      description={
        payslips ? (
          <>
            Download a payslip for each worker below, or open{" "}
            <Link className="underline" href={`/projects/${projectId}/payroll/${runId}`}>
              the pay run
            </Link>
            .
          </>
        ) : undefined
      }
    >
      <ErrorNote error={error} />
      {data ? (
        <>
          <Totals
            items={[
              ["Workers", data.totals.workers],
              ["Basic", formatMoney(data.totals.base)],
              ["Overtime", formatMoney(data.totals.overtime)],
              ["Deductions", formatMoney(data.totals.deductions)],
              ["Net payable", formatMoney(data.totals.net)],
            ]}
          />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Worker</TableHead>
                <TableHead className="text-right">Days</TableHead>
                <TableHead className="text-right">Basic</TableHead>
                <TableHead className="text-right">Net</TableHead>
                <TableHead>{payslips ? "" : "Paid"}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.lines.map((l) => (
                <TableRow key={l.id}>
                  <TableCell className="font-medium">{l.worker_name}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {Number(l.days_present) + Number(l.days_half) / 2}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{formatMoney(l.base_amount)}</TableCell>
                  <TableCell className="text-right font-medium tabular-nums">{formatMoney(l.net_amount)}</TableCell>
                  <TableCell>
                    {payslips ? (
                      <Button
                        size="xs"
                        variant="outline"
                        onClick={() =>
                          downloadFile(`/api/v1/payroll-lines/${l.id}/payslip.pdf`, "payslip.pdf").catch((err) => toast.error(errorMessage(err)))
                        }
                      >
                        <FileDown /> Payslip
                      </Button>
                    ) : l.paid_on ? (
                      formatDate(l.paid_on)
                    ) : (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      ) : null}
    </Preview>
  );
}

function LedgerPreview({ q }: { q: { project_id?: string; contractor_id?: string } }) {
  const { data, error, isFetching } = useLedgerReport(q, true);
  return (
    <Preview title="Contractor ledger" loading={isFetching}>
      <ErrorNote error={error} />
      {data ? (
        <>
          <Totals
            items={[
              ["Agreed", formatMoney(data.agreed)],
              ["Paid", formatMoney(data.paid)],
              ["Balance due", formatMoney(data.balance)],
            ]}
          />
          {data.contracts.length ? (
            <div className="grid gap-4">
              {data.contracts.map(({ contract: c, payments }) => (
                <div key={c.id} className="rounded-lg border p-3">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className="font-medium">
                      {c.contractor_name} · {c.title}{" "}
                      <span className="text-muted-foreground text-sm font-normal">({c.project_code})</span>
                    </p>
                    <Badge variant="outline">{CONTRACT_STATUS[c.status as keyof typeof CONTRACT_STATUS] ?? c.status}</Badge>
                  </div>
                  <p className="text-muted-foreground text-sm tabular-nums">
                    Agreed {formatMoney(c.agreed_amount)} · paid {formatMoney(c.paid_amount)} ·{" "}
                    <span className="text-foreground font-medium">balance {formatMoney(c.balance)}</span>
                  </p>
                  {payments.length ? (
                    <ul className="mt-2 grid gap-1 text-sm">
                      {payments.map((p) => (
                        <li key={p.id} className="flex justify-between gap-2 tabular-nums">
                          <span>
                            {formatDate(p.paid_on)} <span className="text-muted-foreground">· {p.method}{p.reference ? ` · ${p.reference}` : ""}</span>
                          </span>
                          <span>{formatMoney(p.amount)}</span>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-muted-foreground text-sm">No contracts match.</p>
          )}
        </>
      ) : null}
    </Preview>
  );
}

function MaterialsPreview({ q }: { q: Q }) {
  const { data, error, isFetching } = useMaterialsReport(q, true);
  return (
    <Preview title="Material stock & consumption" loading={isFetching}>
      <ErrorNote error={error} />
      {data ? (
        <>
          <Totals
            items={[
              ["Received in period", formatMoney(data.period_received_cost)],
              ["Material cost to date", formatMoney(data.material_cost)],
              ["Of budget", data.cost_pct_of_budget != null ? `${Number(data.cost_pct_of_budget).toFixed(1)}%` : "—"],
              ["Low-stock items", data.low_stock_count],
            ]}
          />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Material</TableHead>
                <TableHead className="text-right">Received</TableHead>
                <TableHead className="text-right">Used</TableHead>
                <TableHead className="text-right">Returned / out</TableHead>
                <TableHead className="text-right">In stock now</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.rows.map((r) => (
                <TableRow key={r.material_id}>
                  <TableCell>
                    <span className="font-medium">{r.name}</span> <span className="text-muted-foreground">({r.unit})</span>
                    {r.low_stock ? (
                      <Badge variant="outline" className="ml-2">
                        Low
                      </Badge>
                    ) : null}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{Number(r.period.received) + Number(r.period.transfer_in)}</TableCell>
                  <TableCell className="text-right tabular-nums">{Number(r.period.consumed)}</TableCell>
                  <TableCell className="text-right tabular-nums">{Number(r.period.returned) + Number(r.period.transfer_out)}</TableCell>
                  <TableCell className="text-right font-medium tabular-nums">{Number(r.balance)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      ) : null}
    </Preview>
  );
}

function ProgressPreview({ q }: { q: Q }) {
  const { data, error, isFetching } = useProgressReport(q, true);
  return (
    <Preview title="Progress report" loading={isFetching}>
      <ErrorNote error={error} />
      {data ? (
        <div className="grid gap-4">
          <Totals
            items={[
              ["Progress", `${Number(data.progress_pct).toFixed(1)}%`],
              ["Time elapsed", `${Number(data.time_elapsed_pct).toFixed(0)}%`],
              ["Schedule", data.on_track ? "On track" : "Behind"],
              ["Daily reports", `${data.dprs_submitted} submitted · ${data.dprs_missing.length} missing`],
            ]}
          />
          <ProgressTrend data={data.series} />
          <div>
            <p className="mb-2 text-sm font-medium">Updates in this period</p>
            {data.updates.length ? (
              <ul className="grid gap-1 text-sm">
                {data.updates.map((u, i) => (
                  <li key={i} className="flex flex-wrap justify-between gap-2">
                    <span>
                      {formatDate(u.effective_date)} · <span className="font-medium">{u.task_name}</span>{" "}
                      <span className="text-muted-foreground">({u.milestone_name})</span>
                    </span>
                    <span className="tabular-nums">
                      {Number(u.previous_pct)}% → {Number(u.new_pct)}%
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground text-sm">No updates.</p>
            )}
          </div>
        </div>
      ) : null}
    </Preview>
  );
}

function SafetyPreview({ q }: { q: Q }) {
  const { data, error, isFetching } = useSafetyReport(q, true);
  const s = data?.summary;
  return (
    <Preview title="Safety report" loading={isFetching}>
      <ErrorNote error={error} />
      {data && s ? (
        <>
          <Totals
            items={[
              ["Violations", s.violations],
              ["Open", s.open_violations],
              ["PPE compliance", s.compliance_pct != null ? `${Number(s.compliance_pct).toFixed(1)}%` : "—"],
              ["Incidents", s.incidents],
            ]}
          />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>When</TableHead>
                <TableHead>Violation</TableHead>
                <TableHead>Worker</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.violations.map((v) => (
                <TableRow key={v.id}>
                  <TableCell className="whitespace-nowrap">{formatDateTime(v.detected_at)}</TableCell>
                  <TableCell>{v.violation_types.map((t) => VIOLATION_TYPE[t] ?? t).join(", ")}</TableCell>
                  <TableCell>{v.worker_name ?? <span className="text-muted-foreground">Unidentified</span>}</TableCell>
                  <TableCell>{VIOLATION_STATUS[v.status] ?? v.status}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          {!data.violations.length ? <p className="text-muted-foreground mt-2 text-sm">No violations in this period.</p> : null}
        </>
      ) : null}
    </Preview>
  );
}

function InsurancePreview({ q }: { q: { project_id?: string; status?: string } }) {
  const { data, error, isFetching } = useInsuranceReport(
    q as { project_id?: string; status?: "active" | "expiring_soon" | "expired" | "upcoming" },
    true,
  );
  return (
    <Preview title="Insurance status" loading={isFetching}>
      <ErrorNote error={error} />
      {data ? (
        <>
          <Totals items={[...data.by_status.map((b) => [b.label, b.count] as [string, number]), ["Uninsured on site", data.uninsured.reduce((s, u) => s + u.workers, 0)]]} />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Policy</TableHead>
                <TableHead>Covers</TableHead>
                <TableHead>Ends</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.policies.map((p) => (
                <TableRow key={p.id}>
                  <TableCell>
                    <span className="font-medium">{p.policy_number}</span>{" "}
                    <span className="text-muted-foreground">· {POLICY_TYPE[p.policy_type] ?? p.policy_type} · {p.provider}</span>
                  </TableCell>
                  <TableCell>{p.worker_name ?? `Site ${p.project_code ?? ""}`}</TableCell>
                  <TableCell className="whitespace-nowrap">{formatDate(p.end_date)}</TableCell>
                  <TableCell>
                    <Badge variant={p.status === "expired" ? "destructive" : p.status === "expiring_soon" ? "secondary" : "outline"}>
                      {POLICY_STATUS[p.status] ?? p.status}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      ) : null}
    </Preview>
  );
}

function SummaryPreview({ projectId }: { projectId: string }) {
  const { data, error, isFetching } = useProjectSummary(projectId, !!projectId);
  const o = data?.overview;
  return (
    <Preview title="Project summary" loading={isFetching} description="The PDF adds milestones, materials, contracts and charts.">
      <ErrorNote error={error} />
      {data && o ? (
        <div className="grid gap-4">
          <Totals
            items={[
              ["Progress", `${Number(o.progress.progress_pct).toFixed(1)}%`],
              ["Schedule", o.progress.on_track ? "On track" : "Behind"],
              ["Spent", o.cost ? formatMoney(o.cost.total) : "—"],
              ["Of budget", o.cost?.pct_of_budget != null ? `${Number(o.cost.pct_of_budget).toFixed(0)}%` : "—"],
              ["Man-days (30 d)", Number(data.man_days_30d)],
              ["Violations (30 d)", data.safety.violations],
            ]}
          />
          <ProgressTrend data={o.progress_trend} />
        </div>
      ) : null}
    </Preview>
  );
}
