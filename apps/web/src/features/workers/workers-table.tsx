"use client";

import Link from "next/link";

import { type Column, DataTable } from "@/components/data-table";
import { StatusBadge } from "@/components/status-badge";
import { type Worker, type WorkerLimited, isFull } from "@/features/workers/api";
import { WorkerAvatar } from "@/features/workers/worker-avatar";
import { formatMoney } from "@/lib/format";
import { TRADE, WAGE_TYPE, WORKER_STATUS } from "@/lib/labels";

type Row = Worker | WorkerLimited;

export function WorkersTable({
  rows,
  loading,
  page,
  total,
  onPageChange,
  empty,
  showProject = true,
  extra,
}: {
  rows: Row[] | undefined;
  loading: boolean;
  page?: number;
  total?: number;
  onPageChange?: (p: number) => void;
  empty?: React.ReactNode;
  showProject?: boolean;
  extra?: Column<Row>;
}) {
  const columns: Column<Row>[] = [
    {
      key: "name",
      header: "Worker",
      cell: (w) => (
        <Link href={`/workers/${w.id}`} className="flex min-w-0 items-center gap-3 hover:underline">
          <WorkerAvatar name={w.full_name} src={w.photo_thumb_url} />
          <div className="min-w-0">
            <p className="truncate font-medium">{w.full_name}</p>
            <p className="text-muted-foreground truncate text-xs">
              {TRADE[w.trade]} · {w.contractor_name ?? "Direct hire"}
            </p>
          </div>
        </Link>
      ),
    },
    ...(showProject
      ? [
          {
            key: "project",
            header: "Current project",
            hideOnMobile: true,
            cell: (w: Row) =>
              w.current_assignment ? (
                <Link href={`/projects/${w.current_assignment.project_id}`} className="text-sm hover:underline">
                  {w.current_assignment.project_code}
                </Link>
              ) : (
                <span className="text-muted-foreground text-sm">Unassigned</span>
              ),
          },
        ]
      : []),
    {
      key: "wage",
      header: "Wage",
      hideOnMobile: true,
      className: "tabular-nums",
      cell: (w) =>
        isFull(w) && w.current_wage ? (
          <span className="text-sm">
            {formatMoney(w.current_wage.rate)}{" "}
            <span className="text-muted-foreground">/{w.current_wage.wage_type === "daily" ? "day" : "month"}</span>
          </span>
        ) : (
          <span className="text-muted-foreground text-sm" title={isFull(w) ? WAGE_TYPE.daily : undefined}>
            —
          </span>
        ),
    },
    { key: "status", header: "Status", cell: (w) => <StatusBadge status={w.status} labels={WORKER_STATUS} /> },
    ...(extra ? [extra] : []),
  ];
  return (
    <DataTable
      columns={columns}
      rows={rows}
      rowKey={(w) => w.id}
      loading={loading}
      page={page}
      total={total}
      onPageChange={onPageChange}
      empty={empty}
    />
  );
}
