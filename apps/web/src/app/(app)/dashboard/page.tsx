"use client";

import { Bell, Building } from "lucide-react";
import Link from "next/link";

import { EmptyState } from "@/components/empty-state";
import { PageHeader } from "@/components/page-header";
import { PageSpinner } from "@/components/route-params";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useMarkRead } from "@/features/notifications/api";
import { ProgressBar } from "@/features/progress/progress-ui";
import { type Dashboard, type ProjectCard, useDashboard } from "@/features/reports/api";
import { AttendanceTrend, CostVsBudget, CountBars } from "@/features/reports/charts";
import { NotificationRow, TileGrid } from "@/features/reports/dashboard-ui";
import { useAuth } from "@/lib/auth/store";
import { formatMoney } from "@/lib/format";
import { t } from "@/lib/i18n";
import { PROJECT_STATUS } from "@/lib/labels";

/** Role-specific dashboard (DSH-01 org admin / site manager / viewer, DSH-03 contractor). */
export default function DashboardPage() {
  const user = useAuth((s) => s.user)!;
  const { data, isLoading } = useDashboard();

  return (
    <>
      <PageHeader
        title={`Welcome, ${user.full_name.split(" ")[0]}`}
        description={`${user.organization?.name ?? ""} · ${t(`roles.${user.role}`)}`}
      />
      {isLoading || !data ? (
        <PageSpinner />
      ) : (
        <DashboardBody data={data} />
      )}
    </>
  );
}

function DashboardBody({ data }: { data: Dashboard }) {
  const isContractor = data.role === "contractor";
  const withCost = data.projects.filter((p) => p.cost && (p.status === "active" || p.status === "planning"));

  return (
    <div className="grid gap-6">
      <TileGrid tiles={data.tiles} />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>{isContractor ? "My crew on site" : "Workers on site"}</CardTitle>
            <CardDescription>Last 14 days, all your projects</CardDescription>
          </CardHeader>
          <CardContent>
            <AttendanceTrend data={data.attendance_trend} />
          </CardContent>
        </Card>
        <AlertsCard alerts={data.alerts} />
      </div>

      {withCost.length ? (
        <Card>
          <CardHeader>
            <CardTitle>Cost vs budget</CardTitle>
            <CardDescription>Finalized payroll, contractor payments and materials received, per live project</CardDescription>
          </CardHeader>
          <CardContent>
            <CostVsBudget rows={withCost.map((p) => ({ id: p.id, label: `${p.code} · ${p.name}`, cost: p.cost! }))} />
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-3">
        <ProjectsCard projects={data.projects} className="lg:col-span-2" />
        <Card>
          <CardHeader>
            <CardTitle>Safety violations</CardTitle>
            <CardDescription>By type, last 30 days</CardDescription>
          </CardHeader>
          <CardContent>
            <CountBars rows={data.violations_by_type} empty="No violations in the last 30 days." />
          </CardContent>
        </Card>
      </div>

      {data.contracts ? (
        <Card>
          <CardHeader>
            <CardTitle>My contracts</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-2">
            {data.contracts.length ? (
              data.contracts.map((c) => (
                <div key={c.id} className="flex flex-wrap items-baseline justify-between gap-2 border-b pb-2 text-sm last:border-0">
                  <span>
                    <span className="font-medium">{c.title}</span>{" "}
                    <span className="text-muted-foreground">· {c.project_code}</span>
                  </span>
                  <span className="text-muted-foreground tabular-nums">
                    paid {formatMoney(c.paid_amount)} of {formatMoney(c.agreed_amount)} ·{" "}
                    <span className="text-foreground font-medium">{formatMoney(c.balance)} due</span>
                  </span>
                </div>
              ))
            ) : (
              <p className="text-muted-foreground text-sm">No contracts.</p>
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function AlertsCard({ alerts }: { alerts: Dashboard["alerts"] }) {
  const markRead = useMarkRead();
  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <div>
          <CardTitle>Alerts</CardTitle>
          <CardDescription>Unread notifications</CardDescription>
        </div>
      </CardHeader>
      <CardContent className="grid gap-1">
        {alerts.length ? (
          alerts.map((n) => <NotificationRow key={n.id} n={n} compact onOpen={(x) => markRead.mutate(x.id)} />)
        ) : (
          <p className="text-muted-foreground flex items-center gap-2 text-sm">
            <Bell className="size-4" /> Nothing needs your attention.
          </p>
        )}
        <Button variant="link" size="sm" className="justify-self-start px-2" nativeButton={false} render={<Link href="/notifications" />}>
          All notifications
        </Button>
      </CardContent>
    </Card>
  );
}

function ProjectsCard({ projects, className }: { projects: ProjectCard[]; className?: string }) {
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Projects</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-1">
        {!projects.length ? (
          <EmptyState icon={Building} title="No projects yet" description="Projects you can access appear here." />
        ) : (
          projects.map((p) => {
            const progress = Number(p.progress_pct);
            return (
              <Link key={p.id} href={`/projects/${p.id}`} className="hover:bg-muted/60 grid gap-1.5 rounded-md px-2 py-2.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">
                    {p.code} · {p.name}
                  </span>
                  <StatusBadge status={p.status} labels={PROJECT_STATUS} />
                  {p.status === "active" ? (
                    p.on_track ? (
                      <Badge variant="secondary">On track</Badge>
                    ) : (
                      <Badge variant="destructive">Behind</Badge>
                    )
                  ) : null}
                </div>
                <div className="flex items-center gap-3">
                  <ProgressBar pct={progress} className="flex-1" />
                  <span className="w-24 text-right text-xs tabular-nums">
                    {progress.toFixed(0)}% <span className="text-muted-foreground">/ {Number(p.time_elapsed_pct).toFixed(0)}% time</span>
                  </span>
                </div>
                <p className="text-muted-foreground text-xs">
                  {p.present_today}/{p.assigned_today} on site today
                  {p.overdue_tasks ? ` · ${p.overdue_tasks} overdue task(s)` : ""}
                  {p.open_violations ? ` · ${p.open_violations} open violation(s)` : ""}
                  {p.low_stock ? ` · ${p.low_stock} low-stock item(s)` : ""}
                </p>
              </Link>
            );
          })
        )}
      </CardContent>
    </Card>
  );
}
