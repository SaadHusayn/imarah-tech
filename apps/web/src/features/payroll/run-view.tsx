"use client";

import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  FileText,
  Loader2,
  Lock,
  Plus,
  RefreshCw,
  Send,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { type Column, DataTable } from "@/components/data-table";
import { NativeSelect } from "@/components/native-select";
import { PageSpinner } from "@/components/route-params";
import { StatusBadge } from "@/components/status-badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import {
  type Line,
  type RunDetail,
  useAddItem,
  useDeleteItem,
  useDeleteRun,
  useFinalize,
  useMarkPaid,
  useRegenerate,
  useRun,
  useSubmitReview,
} from "@/features/payroll/api";
import { RUN_STATUS } from "@/features/payroll/runs";
import { downloadFile, errorMessage } from "@/lib/api/client";
import { formatDate, formatDateTime, formatMoney } from "@/lib/format";
import { todayISO } from "@/lib/forms";
import { PAYMENT_METHOD, TRADE, entries } from "@/lib/labels";
import { cn } from "@/lib/utils";

const ITEM_LABEL = { bonus: "Bonus", allowance: "Allowance", deduction: "Deduction", advance_recovery: "Advance recovery" } as const;
const STATUS_SHORT: Record<string, string> = { present: "P", half_day: "½", absent: "A", leave: "L" };

export function PayrollRunView({ projectId, runId }: { projectId: string; runId: string }) {
  const router = useRouter();
  const { data: run, isLoading, error } = useRun(runId);
  const regenerate = useRegenerate(runId);
  const submit = useSubmitReview(runId);
  const finalize = useFinalize(runId);
  const del = useDeleteRun(projectId);
  const [lineId, setLineId] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<"finalize" | "delete" | null>(null);

  if (isLoading) return <PageSpinner />;
  if (error || !run) return <p className="text-muted-foreground py-12 text-center">Payroll run not found.</p>;

  const editable = run.can_edit && (run.status === "draft" || run.status === "review");
  const unmarked = Number(run.totals.unmarked_days ?? 0);
  const line = run.lines.find((l) => l.id === lineId) ?? null;

  const act = async (fn: () => Promise<unknown>, ok: string) => {
    try {
      await fn();
      toast.success(ok);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const columns: Column<Line>[] = [
    {
      key: "worker",
      header: "Worker",
      cell: (l) => (
        <button type="button" className="text-left hover:underline" onClick={() => setLineId(l.id)}>
          <p className="font-medium">{l.worker_name}</p>
          <p className="text-muted-foreground text-xs">
            {TRADE[l.trade]} · {l.wage_type === "daily" ? "daily" : "monthly"}
          </p>
        </button>
      ),
    },
    {
      key: "days",
      header: "Days P / ½ / A / L",
      hideOnMobile: true,
      className: "tabular-nums text-sm",
      cell: (l) => (
        <span>
          {Number(l.days_present)} / {Number(l.days_half)} / {Number(l.days_absent)} / {Number(l.days_leave)}
          {Number(l.days_unmarked) > 0 ? (
            <Badge variant="destructive" className="ml-2">
              {Number(l.days_unmarked)} not marked
            </Badge>
          ) : null}
        </span>
      ),
    },
    { key: "base", header: "Basic", hideOnMobile: true, className: "text-right tabular-nums", cell: (l) => formatMoney(l.base_amount) },
    { key: "ot", header: "OT", hideOnMobile: true, className: "text-right tabular-nums", cell: (l) => formatMoney(l.overtime_amount) },
    {
      key: "adj",
      header: "Adj.",
      hideOnMobile: true,
      className: "text-right tabular-nums",
      cell: (l) => {
        const v = Number(l.additions_amount) - Number(l.deductions_amount) - Number(l.advance_recovery_amount);
        return v === 0 ? "—" : <span className={v < 0 ? "text-red-600" : "text-emerald-600"}>{formatMoney(v)}</span>;
      },
    },
    { key: "net", header: "Net", className: "text-right tabular-nums font-semibold", cell: (l) => formatMoney(l.net_amount) },
    {
      key: "paid",
      header: "Paid",
      cell: (l) =>
        l.paid_on ? (
          <CheckCircle2 className="size-4 text-emerald-600" aria-label={`Paid ${l.paid_on}`} />
        ) : Number(l.net_amount) === 0 ? (
          <span className="text-muted-foreground text-xs">—</span>
        ) : (
          <span className="text-muted-foreground text-xs">unpaid</span>
        ),
    },
  ];

  return (
    <div className="grid gap-4">
      <Link href={`/projects/${projectId}/payroll`} className="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm">
        <ArrowLeft className="size-4" /> Payroll runs
      </Link>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-semibold">
              {formatDate(run.period_start)} – {formatDate(run.period_end)}
            </h2>
            <StatusBadge status={run.status} labels={RUN_STATUS} />
          </div>
          <p className="text-muted-foreground text-sm">
            {run.scope === "direct" ? "Direct hires" : run.contractor_name} · generated {formatDateTime(run.generated_at)}
            {run.finalized_at ? ` · finalized ${formatDateTime(run.finalized_at)}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {editable ? (
            <Button variant="outline" disabled={regenerate.isPending} onClick={() => act(() => regenerate.mutateAsync(undefined), "Recalculated from latest attendance")}>
              {regenerate.isPending ? <Loader2 className="animate-spin" /> : <RefreshCw />} Recalculate
            </Button>
          ) : null}
          {run.can_edit && run.status === "draft" ? (
            <Button disabled={submit.isPending} onClick={() => act(() => submit.mutateAsync(undefined), "Submitted for review")}>
              <Send /> Submit for review
            </Button>
          ) : null}
          {run.can_edit && run.status === "review" ? (
            <Button onClick={() => setConfirm("finalize")}>
              <Lock /> Finalize
            </Button>
          ) : null}
          <Button
            variant="outline"
            onClick={() => act(() => downloadFile(`/api/v1/payroll-runs/${run.id}/export.csv`, "payroll.csv"), "CSV downloaded")}
          >
            <Download /> CSV
          </Button>
          {editable ? (
            <Button variant="outline" aria-label="Delete run" onClick={() => setConfirm("delete")}>
              <Trash2 />
            </Button>
          ) : null}
        </div>
      </div>

      {unmarked > 0 && run.status !== "paid" ? (
        <Alert variant="destructive">
          <AlertTriangle />
          <AlertTitle>
            {unmarked} unpaid working day{unmarked === 1 ? "" : "s"} with no saved attendance
          </AlertTitle>
          <AlertDescription>
            Daily-wage workers are paid only for days marked present, so these days are paid as zero. (Salaried staff are paid
            for unmarked working days unless marked absent.) If people worked, save those days on the{" "}
            <Link href={`/projects/${projectId}/attendance`} className="underline">
              attendance sheet
            </Link>
            {editable ? ", then press Recalculate." : "."}
          </AlertDescription>
        </Alert>
      ) : null}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ["Workers", String(run.totals.workers)],
          ["Basic + OT", formatMoney(Number(run.totals.base) + Number(run.totals.overtime))],
          ["Adjustments", formatMoney(Number(run.totals.additions) - Number(run.totals.deductions) - Number(run.totals.advance_recovery))],
          ["Net pay", formatMoney(run.totals.net)],
        ].map(([l, v]) => (
          <div key={l} className="bg-muted rounded-lg p-3">
            <p className="text-muted-foreground text-xs">{l}</p>
            <p className="font-semibold tabular-nums">{v}</p>
          </div>
        ))}
      </div>
      {run.status === "finalized" || run.status === "paid" ? (
        <p className="text-muted-foreground text-sm">
          Paid {run.totals.paid_lines} of {run.totals.payable_lines} workers. Attendance for this period is locked.
        </p>
      ) : null}

      <DataTable columns={columns} rows={run.lines} rowKey={(l) => l.id} loading={false} />

      <LineSheet run={run} line={line} onClose={() => setLineId(null)} />

      <ConfirmDialog
        open={confirm === "finalize"}
        onOpenChange={(o) => !o && setConfirm(null)}
        title="Finalize payroll?"
        description={
          <>
            Net pay {formatMoney(run.totals.net)} for {run.totals.workers} workers. Attendance for this period will be locked and
            advances booked as recovered. This cannot be undone.
            {unmarked > 0 ? (
              <strong className="text-destructive mt-2 block">
                {unmarked} daily-wage working day{unmarked === 1 ? " has" : "s have"} no saved attendance and will be paid as zero.
              </strong>
            ) : null}
          </>
        }
        confirmLabel="Finalize"
        pending={finalize.isPending}
        onConfirm={async () => {
          await act(() => finalize.mutateAsync(undefined), "Payroll finalized");
          setConfirm(null);
        }}
      />
      <ConfirmDialog
        open={confirm === "delete"}
        onOpenChange={(o) => !o && setConfirm(null)}
        title="Delete this payroll run?"
        description="The draft and its adjustments are removed. Attendance is unaffected."
        confirmLabel="Delete"
        destructive
        pending={del.isPending}
        onConfirm={async () => {
          try {
            await del.mutateAsync(run.id);
            toast.success("Run deleted");
            router.replace(`/projects/${projectId}/payroll`);
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }}
      />
    </div>
  );
}

function LineSheet({ run, line, onClose }: { run: RunDetail; line: Line | null; onClose: () => void }) {
  const add = useAddItem(run.id);
  const remove = useDeleteItem(run.id);
  const pay = useMarkPaid(run.id);
  const [itemType, setItemType] = useState<"bonus" | "allowance" | "deduction">("bonus");
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [paidOn, setPaidOn] = useState(todayISO());
  const [method, setMethod] = useState<keyof typeof PAYMENT_METHOD>("cash");
  const [reference, setReference] = useState("");
  const editable = run.can_edit && (run.status === "draft" || run.status === "review");
  const final = run.status === "finalized" || run.status === "paid";
  const days = (line?.breakdown as { days?: { date: string; status: string | null; base: string; overtime: string; overtime_hours: string; note?: string }[] })?.days ?? [];

  return (
    <Sheet open={!!line} onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-lg">
        {line ? (
          <>
            <SheetHeader>
              <SheetTitle>{line.worker_name}</SheetTitle>
              <SheetDescription>
                {formatDate(run.period_start)} – {formatDate(run.period_end)} · {line.wage_type === "daily" ? "Daily wage" : "Monthly salary"}
              </SheetDescription>
            </SheetHeader>
            <div className="grid gap-5 px-4 pb-8">
              <section>
                <h3 className="mb-2 text-sm font-medium">Days</h3>
                <div className="grid grid-cols-7 gap-1 text-center text-xs">
                  {days.map((d) => (
                    <div
                      key={d.date}
                      title={`${d.date}: ${d.status ?? "not marked"}${d.note ? ` (${d.note})` : ""}`}
                      data-paid-unmarked={!d.status && d.note ? "" : undefined}
                      className={cn(
                        "rounded-md border p-1",
                        d.status === "present" && "border-emerald-300 bg-emerald-50 dark:bg-emerald-950",
                        d.status === "half_day" && "border-amber-300 bg-amber-50 dark:bg-amber-950",
                        d.status === "absent" && "border-red-300 bg-red-50 dark:bg-red-950",
                        d.status === "leave" && "border-sky-300 bg-sky-50 dark:bg-sky-950",
                      )}
                    >
                      <p className="text-muted-foreground">{d.date.slice(8)}</p>
                      <p className="font-semibold">{d.status ? STATUS_SHORT[d.status] : "–"}</p>
                    </div>
                  ))}
                </div>
              </section>

              <section className="grid gap-1 text-sm">
                <Row label="Basic pay" value={formatMoney(line.base_amount)} />
                <Row label={`Overtime (${Number(line.overtime_hours)} h)`} value={formatMoney(line.overtime_amount)} />
                {line.items.map((it) => (
                  <div key={it.id} className="flex items-center justify-between gap-2">
                    <span className="text-muted-foreground">
                      {ITEM_LABEL[it.type]}
                      {it.note ? ` · ${it.note}` : ""}
                    </span>
                    <span className="flex items-center gap-1 tabular-nums">
                      {it.type === "deduction" || it.type === "advance_recovery" ? "−" : "+"}
                      {formatMoney(it.amount)}
                      {editable && !it.auto ? (
                        <Button
                          variant="ghost"
                          size="icon-xs"
                          aria-label="Remove"
                          onClick={() => remove.mutateAsync(it.id).catch((err) => toast.error(errorMessage(err)))}
                        >
                          <Trash2 />
                        </Button>
                      ) : null}
                    </span>
                  </div>
                ))}
                <div className="mt-1 flex justify-between border-t pt-2 font-semibold">
                  <span>Net pay</span>
                  <span className="tabular-nums">{formatMoney(line.net_amount)}</span>
                </div>
              </section>

              {editable ? (
                <section className="grid gap-2 rounded-lg border p-3">
                  <h3 className="text-sm font-medium">Add adjustment</h3>
                  <div className="grid grid-cols-2 gap-2">
                    <NativeSelect value={itemType} onChange={(e) => setItemType(e.target.value as typeof itemType)} aria-label="Type">
                      <option value="bonus">Bonus</option>
                      <option value="allowance">Allowance</option>
                      <option value="deduction">Deduction</option>
                    </NativeSelect>
                    <Input inputMode="decimal" placeholder="Amount" value={amount} onChange={(e) => setAmount(e.target.value)} />
                  </div>
                  <Input placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
                  <Button
                    variant="outline"
                    disabled={!/^\d+(\.\d{1,2})?$/.test(amount) || Number(amount) <= 0 || add.isPending}
                    onClick={async () => {
                      try {
                        await add.mutateAsync({ lineId: line.id, body: { type: itemType, amount, note: note.trim() || null } });
                        setAmount("");
                        setNote("");
                      } catch (err) {
                        toast.error(errorMessage(err));
                      }
                    }}
                  >
                    {add.isPending ? <Loader2 className="animate-spin" /> : <Plus />} Add
                  </Button>
                  <p className="text-muted-foreground text-xs">Advances are recovered automatically from net pay.</p>
                </section>
              ) : null}

              {final && run.can_edit && Number(line.net_amount) > 0 && !line.paid_on ? (
                <section className="grid gap-2 rounded-lg border p-3">
                  <h3 className="text-sm font-medium">Record payment</h3>
                  <div className="grid grid-cols-2 gap-2">
                    <Input type="date" value={paidOn} onChange={(e) => setPaidOn(e.target.value)} aria-label="Paid on" />
                    <NativeSelect value={method} onChange={(e) => setMethod(e.target.value as typeof method)} aria-label="Method">
                      {entries(PAYMENT_METHOD).map(([k, l]) => (
                        <option key={k} value={k}>
                          {l}
                        </option>
                      ))}
                    </NativeSelect>
                  </div>
                  <Input placeholder="Reference (optional)" value={reference} onChange={(e) => setReference(e.target.value)} />
                  <Button
                    disabled={pay.isPending}
                    onClick={async () => {
                      try {
                        await pay.mutateAsync({ lineId: line.id, body: { paid_on: paidOn, method, reference: reference.trim() || null } });
                        toast.success("Payment recorded");
                      } catch (err) {
                        toast.error(errorMessage(err));
                      }
                    }}
                  >
                    {pay.isPending ? <Loader2 className="animate-spin" /> : <CheckCircle2 />} Mark paid {formatMoney(line.net_amount)}
                  </Button>
                </section>
              ) : null}
              {line.paid_on ? (
                <p className="text-sm text-emerald-700 dark:text-emerald-400">
                  Paid {formatDate(line.paid_on)} by {line.payment_method ? PAYMENT_METHOD[line.payment_method] : ""}
                  {line.payment_reference ? ` · ${line.payment_reference}` : ""}
                </p>
              ) : null}

              <Button
                variant="outline"
                onClick={() =>
                  downloadFile(`/api/v1/payroll-lines/${line.id}/payslip.pdf`, "payslip.pdf").catch((err) => toast.error(errorMessage(err)))
                }
              >
                <FileText /> Download payslip (PDF)
              </Button>
            </div>
          </>
        ) : null}
      </SheetContent>
    </Sheet>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-2">
      <span className="text-muted-foreground">{label}</span>
      <span className="tabular-nums">{value}</span>
    </div>
  );
}
