"use client";

import { Boxes, FileDown, Loader2, MapPin, ShieldAlert, UserX } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { DetailRow } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useProject } from "@/features/projects/api";
import { type ProjectOverview as Overview, type Tile, useProjectOverview } from "@/features/reports/api";
import { AttendanceTrend, CostVsBudget, ProgressTrend } from "@/features/reports/charts";
import { TileGrid } from "@/features/reports/dashboard-ui";
import { downloadFile, errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate, formatMoney } from "@/lib/format";

/** Project dashboard (DSH-02). */
export function ProjectOverview({ projectId }: { projectId: string }) {
  const role = useAuth((s) => s.user?.role);
  const { data: project } = useProject(projectId);
  const { data: ov } = useProjectOverview(projectId);
  const [downloading, setDownloading] = useState(false);
  if (!project || !ov) return null;

  const base = `/projects/${projectId}`;
  const manager = role === "org_admin" || role === "site_manager";

  return (
    <div className="grid gap-6">
      <TileGrid tiles={tiles(ov, base)} />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Progress over time</CardTitle>
            <CardDescription>
              {Number(ov.progress.progress_pct).toFixed(1)}% done · {Number(ov.progress.time_elapsed_pct).toFixed(0)}% of
              time used
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ProgressTrend data={ov.progress_trend} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Workers on site</CardTitle>
            <CardDescription>Last 14 days</CardDescription>
          </CardHeader>
          <CardContent>
            <AttendanceTrend data={ov.attendance_trend} />
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <NeedsAttention ov={ov} base={base} />
        <Card>
          <CardHeader className="flex-row items-start justify-between gap-2">
            <div>
              <CardTitle>Details</CardTitle>
            </div>
            {manager ? (
              <Button
                variant="outline"
                size="sm"
                disabled={downloading}
                onClick={async () => {
                  setDownloading(true);
                  try {
                    await downloadFile(`/api/v1/reports/project-summary/${projectId}?format=pdf`, "project-summary.pdf");
                  } catch (err) {
                    toast.error(errorMessage(err));
                  } finally {
                    setDownloading(false);
                  }
                }}
              >
                {downloading ? <Loader2 className="animate-spin" /> : <FileDown />} Summary PDF
              </Button>
            ) : null}
          </CardHeader>
          <CardContent>
            <dl className="divide-y">
              <DetailRow label="Client">{project.client_name}</DetailRow>
              <DetailRow label="Address">
                {project.address ? (
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="size-3.5" /> {project.address}
                  </span>
                ) : null}
              </DetailRow>
              <DetailRow label="Start">{formatDate(project.start_date)}</DetailRow>
              <DetailRow label="Expected end">{formatDate(project.expected_end_date)}</DetailRow>
              {project.actual_end_date ? <DetailRow label="Completed">{formatDate(project.actual_end_date)}</DetailRow> : null}
              <DetailRow label="Budget">{formatMoney(project.budget)}</DetailRow>
            </dl>
          </CardContent>
        </Card>
      </div>

      {ov.cost ? (
        <Card>
          <CardHeader>
            <CardTitle>Cost vs budget</CardTitle>
            <CardDescription>
              Labour {formatMoney(ov.cost.labour)} · contractors {formatMoney(ov.cost.contractors)} · materials{" "}
              {formatMoney(ov.cost.materials)}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <CostVsBudget rows={[{ id: projectId, label: "Spent so far", cost: ov.cost }]} />
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function tiles(ov: Overview, base: string): Tile[] {
  const a = ov.attendance_today;
  const s = ov.safety;
  return [
    {
      key: "present",
      label: "On site today",
      value: `${a.present + a.half_day} / ${a.assigned}`,
      hint: a.unmarked ? `${a.unmarked} not marked` : "all marked",
      tone: a.unmarked ? "warn" : "good",
      href: `${base}/attendance`,
    },
    {
      key: "progress",
      label: "Progress",
      value: `${Number(ov.progress.progress_pct).toFixed(0)}%`,
      hint: ov.progress.on_track ? "on track" : `behind · ${ov.progress.overdue_tasks} overdue task(s)`,
      tone: ov.progress.on_track ? "good" : "bad",
      href: `${base}/plan`,
    },
    {
      key: "violations",
      label: "Open violations",
      value: String(s.open_violations),
      hint:
        s.compliance_pct_30d != null
          ? `${Number(s.compliance_pct_30d).toFixed(0)}% PPE compliance (30 d)`
          : `${s.violations_30d} in 30 days`,
      tone: s.open_violations ? "bad" : "good",
      href: `${base}/safety`,
    },
    {
      key: "low_stock",
      label: "Low-stock items",
      value: String(ov.low_stock.length),
      tone: ov.low_stock.length ? "warn" : "good",
      hint: s.days_since_last_injury != null ? `${s.days_since_last_injury} days since last injury` : undefined,
      href: `${base}/materials`,
    },
  ];
}

function NeedsAttention({ ov, base }: { ov: Overview; base: string }) {
  const items: { key: string; icon: typeof Boxes; text: React.ReactNode; href: string; bad?: boolean }[] = [
    ...ov.low_stock.map((m) => ({
      key: `m-${m.material_id}`,
      icon: Boxes,
      text: (
        <>
          Low stock: <span className="font-medium">{m.name}</span> — {Number(m.balance)} {m.unit} left
          {m.reorder_level != null ? ` (reorder at ${Number(m.reorder_level)})` : ""}
        </>
      ),
      href: `${base}/materials`,
    })),
    ...(ov.expiring_insurance ?? []).map((p) => ({
      key: `p-${p.id}`,
      icon: ShieldAlert,
      bad: p.status === "expired",
      text: (
        <>
          Insurance {p.status === "expired" ? "expired" : `expires in ${p.days_to_expiry} day(s)`}:{" "}
          <span className="font-medium">{p.label}</span> ({p.provider}, {formatDate(p.end_date)})
        </>
      ),
      href: `${base}/insurance`,
    })),
    ...(ov.uninsured_workers
      ? [
          {
            key: "uninsured",
            icon: UserX,
            bad: true,
            text: <>{ov.uninsured_workers} worker(s) on site without insurance cover</>,
            href: `${base}/insurance`,
          },
        ]
      : []),
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          Needs attention {items.length ? <Badge variant="secondary">{items.length}</Badge> : null}
        </CardTitle>
      </CardHeader>
      <CardContent className="grid gap-1">
        {items.length ? (
          items.map((i) => (
            <Link key={i.key} href={i.href} className="hover:bg-muted/60 flex items-start gap-2 rounded-md px-2 py-1.5 text-sm">
              <i.icon className={`mt-0.5 size-4 shrink-0 ${i.bad ? "text-destructive" : "text-muted-foreground"}`} />
              <span>{i.text}</span>
            </Link>
          ))
        ) : (
          <p className="text-muted-foreground text-sm">Nothing right now — stock, insurance and cover look fine.</p>
        )}
      </CardContent>
    </Card>
  );
}
