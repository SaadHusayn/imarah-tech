"use client";

import { Loader2, Plus, Wallet } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { type Column, DataTable } from "@/components/data-table";
import { EmptyState } from "@/components/empty-state";
import { FormField } from "@/components/form-field";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { type Run, useCreateRun, useRuns } from "@/features/payroll/api";
import { ApiError, errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate, formatMoney } from "@/lib/format";
import { todayISO } from "@/lib/forms";
import { t } from "@/lib/i18n";
import { toast } from "sonner";

export const RUN_STATUS = { draft: "Draft", review: "In review", finalized: "Finalized", paid: "Paid" } as const;

function lastWeekISO(): string {
  const d = new Date();
  d.setDate(d.getDate() - 7);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function PayrollRuns({ projectId }: { projectId: string }) {
  const router = useRouter();
  const role = useAuth((s) => s.user?.role);
  const canCreate = role === "org_admin" || role === "site_manager" || role === "contractor";
  const { data, isLoading } = useRuns(projectId);
  const [open, setOpen] = useState(false);

  const columns: Column<Run>[] = [
    {
      key: "period",
      header: "Pay period",
      cell: (r) => (
        <Link href={`/projects/${projectId}/payroll/${r.id}`} className="font-medium hover:underline">
          {formatDate(r.period_start)} – {formatDate(r.period_end)}
        </Link>
      ),
    },
    {
      key: "scope",
      header: "Who",
      hideOnMobile: true,
      cell: (r) => (r.scope === "direct" ? "Direct hires" : (r.contractor_name ?? "Contractor crew")),
    },
    { key: "workers", header: "Workers", className: "tabular-nums", hideOnMobile: true, cell: (r) => r.totals.workers },
    { key: "net", header: "Net pay", className: "text-right tabular-nums font-medium", cell: (r) => formatMoney(r.totals.net) },
    { key: "status", header: "Status", cell: (r) => <StatusBadge status={r.status} labels={RUN_STATUS} /> },
  ];

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-muted-foreground text-sm">
          {role === "contractor"
            ? "Payroll for your crew on this project."
            : "Payroll for direct hires. Contractors run payroll for their own crews; you can view those runs here."}{" "}
          Records only — no money moves through the app.
        </p>
        {canCreate ? (
          <Button onClick={() => setOpen(true)}>
            <Plus /> New payroll run
          </Button>
        ) : null}
      </div>
      <DataTable
        columns={columns}
        rows={data}
        rowKey={(r) => r.id}
        loading={isLoading}
        empty={<EmptyState icon={Wallet} title="No payroll runs yet" description="Generate one from saved attendance for a pay period." />}
      />
      <NewRunDialog
        projectId={projectId}
        open={open}
        onClose={() => setOpen(false)}
        onCreated={(id) => router.push(`/projects/${projectId}/payroll/${id}`)}
      />
    </div>
  );
}

function NewRunDialog({
  projectId,
  open,
  onClose,
  onCreated,
}: {
  projectId: string;
  open: boolean;
  onClose: () => void;
  onCreated: (id: string) => void;
}) {
  const create = useCreateRun(projectId);
  const [day, setDay] = useState(lastWeekISO());
  const [error, setError] = useState<string | null>(null);

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setError(null);
          onClose();
        }
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>New payroll run</DialogTitle>
          <DialogDescription>
            Pick any date in the pay period. The run covers the whole week or month (per your organization settings) and is
            calculated from saved attendance and wage history.
          </DialogDescription>
        </DialogHeader>
        <FormField label="A date in the pay period" htmlFor="run_day" error={error ?? undefined}>
          <Input id="run_day" type="date" max={todayISO()} value={day} onChange={(e) => setDay(e.target.value)} />
        </FormField>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button
            disabled={!day || create.isPending}
            onClick={async () => {
              setError(null);
              try {
                const run = await create.mutateAsync({ period_date: day });
                toast.success("Payroll generated");
                onClose();
                onCreated(run.id);
              } catch (err) {
                if (err instanceof ApiError && ["PAYROLL_OVERLAP", "NO_WORKERS"].includes(err.code)) setError(err.message);
                else toast.error(errorMessage(err));
              }
            }}
          >
            {create.isPending ? <Loader2 className="animate-spin" /> : null}
            Generate
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
