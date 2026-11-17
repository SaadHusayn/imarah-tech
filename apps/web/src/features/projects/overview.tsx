"use client";

import { FileSignature, HardHat, ListChecks, MapPin } from "lucide-react";
import Link from "next/link";

import { DetailRow } from "@/components/status-badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useContracts } from "@/features/contractors/api";
import { useMilestones, useProject, useTasks } from "@/features/projects/api";
import { useWorkers } from "@/features/workers/api";
import { useAuth } from "@/lib/auth/store";
import { formatDate, formatMoney } from "@/lib/format";

function Stat({ icon: Icon, label, value, href }: { icon: typeof HardHat; label: string; value: React.ReactNode; href: string }) {
  return (
    <Link href={href} className="group">
      <Card size="sm" className="group-hover:ring-ring/40 h-full transition-shadow">
        <CardContent className="flex items-center gap-3">
          <div className="bg-muted rounded-lg p-2">
            <Icon className="text-muted-foreground size-5" />
          </div>
          <div>
            <p className="text-2xl font-semibold tabular-nums">{value}</p>
            <p className="text-muted-foreground text-xs">{label}</p>
          </div>
        </CardContent>
      </Card>
    </Link>
  );
}

export function ProjectOverview({ projectId }: { projectId: string }) {
  const role = useAuth((s) => s.user?.role);
  const { data: project } = useProject(projectId);
  const workers = useWorkers({ page: 1, project_id: projectId });
  const contracts = useContracts({ project_id: projectId }, role !== "viewer");
  const milestones = useMilestones(projectId);
  const tasks = useTasks(projectId);
  if (!project) return null;

  const base = `/projects/${projectId}`;
  const overdue = tasks.data?.filter((t) => t.is_overdue).length ?? 0;
  const contractTotal = contracts.data?.items.reduce((s, c) => s + Number(c.agreed_amount), 0) ?? 0;

  return (
    <div className="grid gap-6">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat icon={HardHat} label="Workers on site today" value={workers.data?.total ?? "—"} href={`${base}/workers`} />
        <Stat icon={ListChecks} label="Tasks" value={tasks.data?.length ?? "—"} href={`${base}/plan`} />
        <Stat icon={ListChecks} label="Overdue tasks" value={overdue} href={`${base}/plan`} />
        {role !== "viewer" ? (
          <Stat icon={FileSignature} label="Contracts" value={contracts.data?.total ?? "—"} href={`${base}/contracts`} />
        ) : null}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Details</CardTitle>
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
              {role !== "viewer" ? <DetailRow label="Contracted">{formatMoney(contractTotal)}</DetailRow> : null}
              <DetailRow label="Location">
                {project.latitude != null && project.longitude != null ? `${project.latitude}, ${project.longitude}` : null}
              </DetailRow>
            </dl>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Plan</CardTitle>
            <CardDescription>
              {milestones.data
                ? milestones.data.weights_valid
                  ? "Milestone weights add up to 100%."
                  : `Milestone weights total ${Number(milestones.data.weights_total)}% — should be 100%.`
                : ""}
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-2 text-sm">
            {milestones.data?.items.length ? (
              milestones.data.items.map((m) => (
                <div key={m.id} className="flex items-center justify-between gap-2">
                  <span className="truncate">{m.name}</span>
                  <span className="text-muted-foreground shrink-0 tabular-nums">
                    {Number(m.weight_pct)}% · {m.task_count} tasks
                  </span>
                </div>
              ))
            ) : (
              <p className="text-muted-foreground">No milestones yet.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
