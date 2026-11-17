"use client";

import {
  AlertTriangle,
  CalendarPlus,
  ChevronRight,
  FileText,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { EmptyState } from "@/components/empty-state";
import { PageSpinner } from "@/components/route-params";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useDprList } from "@/features/progress/api";
import { useAuth } from "@/lib/auth/store";
import { formatDate } from "@/lib/format";
import { todayISO } from "@/lib/forms";

export function DprList({ projectId }: { projectId: string }) {
  const router = useRouter();
  const role = useAuth((s) => s.user?.role);
  const canWrite = role === "org_admin" || role === "site_manager";
  const { data, isLoading } = useDprList(projectId);
  const [day, setDay] = useState(todayISO());
  if (isLoading || !data) return <PageSpinner />;
  const missing = data.filter((d) => d.status === null).length;
  const base = `/projects/${projectId}/reports`;

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-muted-foreground text-sm">
          Last 30 days. Manpower and materials are filled in from attendance and
          the stock ledger.
        </p>
        <div className="flex gap-2">
          <Input
            type="date"
            className="w-40"
            max={todayISO()}
            value={day}
            onChange={(e) => setDay(e.target.value)}
            aria-label="Report date"
          />
          <Button onClick={() => day && router.push(`${base}/${day}`)}>
            <CalendarPlus /> {canWrite ? "Write report" : "Open"}
          </Button>
        </div>
      </div>
      {missing > 0 && canWrite ? (
        <p className="flex items-center gap-2 text-sm text-amber-700 dark:text-amber-400">
          <AlertTriangle className="size-4" /> {missing} day
          {missing === 1 ? "" : "s"} with workers on site but no report.
        </p>
      ) : null}
      {data.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No reports yet"
          description="Reports appear here once attendance is marked or a report is written."
        />
      ) : (
        <ul className="divide-y rounded-xl border">
          {data.map((d) => (
            <li key={d.report_date}>
              <Link
                href={`${base}/${d.report_date}`}
                className="hover:bg-muted/50 flex items-center gap-3 px-4 py-3"
              >
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{formatDate(d.report_date)}</p>
                  <p className="text-muted-foreground text-xs">
                    {d.headcount} on site
                    {d.issues
                      ? ` · ${d.issues} issue${d.issues === 1 ? "" : "s"}`
                      : ""}
                  </p>
                </div>
                {d.is_late ? <Badge variant="outline">late</Badge> : null}
                {d.status ? (
                  <StatusBadge
                    status={d.status}
                    labels={{ draft: "Draft", submitted: "Submitted" }}
                  />
                ) : (
                  <Badge variant="destructive">Missing</Badge>
                )}
                <ChevronRight className="text-muted-foreground size-4" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
