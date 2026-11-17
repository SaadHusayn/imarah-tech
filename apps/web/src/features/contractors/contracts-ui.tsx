"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Banknote, Loader2, MoreHorizontal, Pencil, Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { type Column, DataTable } from "@/components/data-table";
import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import {
  type Contract,
  useAddPayment,
  useContract,
  useArchivePayment,
  useContractors,
  usePayments,
  useSaveContract,
} from "@/features/contractors/api";
import { useProjectOptions } from "@/features/projects/api";
import { errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate, formatMoney } from "@/lib/format";
import { decimalString, handleFormError, nn, todayISO } from "@/lib/forms";
import { t } from "@/lib/i18n";
import { CONTRACT_STATUS, PAYMENT_METHOD, entries } from "@/lib/labels";

// ---- table -----------------------------------------------------------------
export function ContractsTable({
  contracts,
  loading,
  show,
  onEdit,
  onPayments,
}: {
  contracts: Contract[] | undefined;
  loading: boolean;
  show: "contractor" | "project";
  onEdit?: (c: Contract) => void;
  onPayments: (c: Contract) => void;
}) {
  const columns: Column<Contract>[] = [
    {
      key: "title",
      header: "Contract",
      cell: (c) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{c.title}</p>
          <p className="text-muted-foreground truncate text-xs">
            {show === "contractor" ? c.contractor_name : `${c.project_code} · ${c.project_name}`}
          </p>
        </div>
      ),
    },
    { key: "agreed", header: "Agreed", className: "text-right tabular-nums", cell: (c) => formatMoney(c.agreed_amount) },
    { key: "paid", header: "Paid", className: "text-right tabular-nums", hideOnMobile: true, cell: (c) => formatMoney(c.paid_amount) },
    {
      key: "balance",
      header: "Balance",
      className: "text-right tabular-nums font-medium",
      cell: (c) => formatMoney(c.balance),
    },
    { key: "status", header: "Status", hideOnMobile: true, cell: (c) => <StatusBadge status={c.status} labels={CONTRACT_STATUS} /> },
    {
      key: "actions",
      header: <span className="sr-only">{t("common.actions")}</span>,
      className: "w-10 text-right",
      cell: (c) => (
        <DropdownMenu>
          <DropdownMenuTrigger render={<Button variant="ghost" size="icon" aria-label={`Actions for ${c.title}`} />}>
            <MoreHorizontal />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-44">
            <DropdownMenuItem onClick={() => onPayments(c)}>
              <Banknote /> Payments
            </DropdownMenuItem>
            {onEdit ? (
              <DropdownMenuItem onClick={() => onEdit(c)}>
                <Pencil /> {t("common.edit")}
              </DropdownMenuItem>
            ) : null}
          </DropdownMenuContent>
        </DropdownMenu>
      ),
    },
  ];
  return (
    <DataTable columns={columns} rows={contracts} rowKey={(c) => c.id} loading={loading} empty="No contracts yet." />
  );
}

// ---- create / edit ----------------------------------------------------------
const schema = z
  .object({
    contractor_id: z.string().min(1, "Pick a contractor"),
    project_id: z.string().min(1, "Pick a project"),
    title: z.string().trim().min(1, "Required").max(200),
    scope: z.string().max(5000),
    agreed_amount: decimalString("Amount"),
    start_date: z.string(),
    end_date: z.string(),
    status: z.enum(["draft", "active", "completed", "cancelled"]),
  })
  .refine((v) => !v.start_date || !v.end_date || v.end_date >= v.start_date, {
    path: ["end_date"],
    message: "Must be on or after start",
  });
type Values = z.infer<typeof schema>;

export function ContractDialog({
  open,
  onClose,
  contract,
  fixedProjectId,
  fixedContractorId,
}: {
  open: boolean;
  onClose: () => void;
  contract?: Contract;
  fixedProjectId?: string;
  fixedContractorId?: string;
}) {
  const save = useSaveContract();
  const contractors = useContractors({ pageSize: 100, status: "active" }, open && !fixedContractorId && !contract);
  const projects = useProjectOptions();
  const form = useForm<Values>({ resolver: zodResolver(schema) });
  useEffect(() => {
    if (open)
      form.reset({
        contractor_id: contract?.contractor_id ?? fixedContractorId ?? "",
        project_id: contract?.project_id ?? fixedProjectId ?? "",
        title: contract?.title ?? "",
        scope: contract?.scope ?? "",
        agreed_amount: contract ? String(Number(contract.agreed_amount)) : "",
        start_date: contract?.start_date ?? "",
        end_date: contract?.end_date ?? "",
        status: contract?.status ?? "active",
      });
  }, [open, contract, fixedContractorId, fixedProjectId, form]);

  const onSubmit = form.handleSubmit(async (v) => {
    const common = {
      title: v.title,
      scope: nn(v.scope),
      agreed_amount: v.agreed_amount,
      start_date: nn(v.start_date),
      end_date: nn(v.end_date),
      status: v.status,
    };
    try {
      await save.mutateAsync(
        contract
          ? { id: contract.id, body: common }
          : { body: { ...common, contractor_id: v.contractor_id, project_id: v.project_id } },
      );
      toast.success(contract ? "Contract updated" : "Contract created");
      onClose();
    } catch (err) {
      handleFormError(form, err, { CONTRACTOR_INACTIVE: "contractor_id" });
    }
  });
  const { errors } = form.formState;
  const editableParties = !contract;

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{contract ? "Edit contract" : "New contract"}</DialogTitle>
          <DialogDescription>Agreed scope and amount. Payments are recorded against it.</DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2" noValidate>
          {editableParties && !fixedContractorId ? (
            <FormField label="Contractor" htmlFor="c_contractor" error={errors.contractor_id?.message} className="sm:col-span-2">
              <NativeSelect id="c_contractor" {...form.register("contractor_id")}>
                <option value="">Select…</option>
                {contractors.data?.items.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                    {c.company_name ? ` (${c.company_name})` : ""}
                  </option>
                ))}
              </NativeSelect>
            </FormField>
          ) : null}
          {editableParties && !fixedProjectId ? (
            <FormField label="Project" htmlFor="c_project" error={errors.project_id?.message} className="sm:col-span-2">
              <NativeSelect id="c_project" {...form.register("project_id")}>
                <option value="">Select…</option>
                {projects.data?.items.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} · {p.name}
                  </option>
                ))}
              </NativeSelect>
            </FormField>
          ) : null}
          <FormField label="Title" htmlFor="c_title" error={errors.title?.message} className="sm:col-span-2">
            <Input id="c_title" placeholder="e.g. Brickwork Block A" {...form.register("title")} />
          </FormField>
          <FormField label="Agreed amount (PKR)" htmlFor="c_amount" error={errors.agreed_amount?.message}>
            <Input id="c_amount" inputMode="decimal" {...form.register("agreed_amount")} />
          </FormField>
          <FormField label="Status" htmlFor="c_status">
            <NativeSelect id="c_status" {...form.register("status")}>
              {entries(CONTRACT_STATUS).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField label="Start" htmlFor="c_start">
            <Input id="c_start" type="date" {...form.register("start_date")} />
          </FormField>
          <FormField label="End" htmlFor="c_end" error={errors.end_date?.message}>
            <Input id="c_end" type="date" {...form.register("end_date")} />
          </FormField>
          <FormField label="Scope of work" htmlFor="c_scope" className="sm:col-span-2">
            <Textarea id="c_scope" rows={3} {...form.register("scope")} />
          </FormField>
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={onClose}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={save.isPending}>
              {save.isPending ? <Loader2 className="animate-spin" /> : null}
              {t("common.save")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

// ---- payments ---------------------------------------------------------------
const paymentSchema = z.object({
  paid_on: z.string().min(1, "Required"),
  amount: decimalString("Amount", { allowZero: false }),
  method: z.enum(["cash", "bank", "cheque", "jazzcash", "easypaisa"]),
  reference: z.string().max(100),
  note: z.string().max(1000),
});
type PaymentValues = z.infer<typeof paymentSchema>;

export function PaymentsSheet({ contract: initial, onClose }: { contract: Contract | null; onClose: () => void }) {
  const live = useContract(initial?.id);
  const contract = initial ? (live.data ?? initial) : null;
  const isAdmin = useAuth((s) => s.user?.role === "org_admin");
  const payments = usePayments(contract?.id ?? "", !!contract);
  const add = useAddPayment(contract?.id ?? "");
  const remove = useArchivePayment(contract?.id ?? "");
  const [adding, setAdding] = useState(false);
  const [toRemove, setToRemove] = useState<string | null>(null);
  const form = useForm<PaymentValues>({
    resolver: zodResolver(paymentSchema),
    defaultValues: { paid_on: todayISO(), amount: "", method: "bank", reference: "", note: "" },
  });
  const { errors } = form.formState;

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      await add.mutateAsync({ ...v, reference: nn(v.reference), note: nn(v.note) });
      toast.success("Payment recorded");
      form.reset({ paid_on: todayISO(), amount: "", method: v.method, reference: "", note: "" });
      setAdding(false);
    } catch (err) {
      handleFormError(form, err);
    }
  });

  return (
    <Sheet open={!!contract} onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-md">
        <SheetHeader>
          <SheetTitle>Payments</SheetTitle>
          <SheetDescription>
            {contract?.title} · {contract?.contractor_name}
          </SheetDescription>
        </SheetHeader>
        {contract ? (
          <div className="grid gap-4 px-4 pb-6">
            <div className="grid grid-cols-3 gap-2 text-center">
              {[
                ["Agreed", contract.agreed_amount],
                ["Paid", contract.paid_amount],
                ["Balance", contract.balance],
              ].map(([l, v]) => (
                <div key={l} className="bg-muted rounded-lg p-2">
                  <p className="text-muted-foreground text-xs">{l}</p>
                  <p className="text-sm font-semibold tabular-nums">{formatMoney(v)}</p>
                </div>
              ))}
            </div>
            <p className="text-muted-foreground text-xs">Records only — no money is transferred by Imarah.Tech.</p>

            {isAdmin && contract.status !== "cancelled" ? (
              adding ? (
                <form onSubmit={onSubmit} className="grid gap-3 rounded-lg border p-3" noValidate>
                  <div className="grid grid-cols-2 gap-3">
                    <FormField label="Date" htmlFor="pay_date" error={errors.paid_on?.message}>
                      <Input id="pay_date" type="date" {...form.register("paid_on")} />
                    </FormField>
                    <FormField label="Amount (PKR)" htmlFor="pay_amount" error={errors.amount?.message}>
                      <Input id="pay_amount" inputMode="decimal" {...form.register("amount")} />
                    </FormField>
                    <FormField label="Method" htmlFor="pay_method">
                      <NativeSelect id="pay_method" {...form.register("method")}>
                        {entries(PAYMENT_METHOD).map(([k, l]) => (
                          <option key={k} value={k}>
                            {l}
                          </option>
                        ))}
                      </NativeSelect>
                    </FormField>
                    <FormField label="Reference" htmlFor="pay_ref">
                      <Input id="pay_ref" placeholder="Txn / cheque no." {...form.register("reference")} />
                    </FormField>
                  </div>
                  <FormField label="Note" htmlFor="pay_note">
                    <Input id="pay_note" {...form.register("note")} />
                  </FormField>
                  <div className="flex justify-end gap-2">
                    <Button type="button" variant="outline" onClick={() => setAdding(false)}>
                      {t("common.cancel")}
                    </Button>
                    <Button type="submit" disabled={add.isPending}>
                      {add.isPending ? <Loader2 className="animate-spin" /> : null}
                      Record payment
                    </Button>
                  </div>
                </form>
              ) : (
                <Button variant="outline" onClick={() => setAdding(true)}>
                  <Plus /> Record payment
                </Button>
              )
            ) : null}

            <ul className="divide-y rounded-lg border">
              {payments.data?.length ? (
                payments.data.map((p) => (
                  <li key={p.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                    <div className="min-w-0 flex-1">
                      <p className="font-medium tabular-nums">{formatMoney(p.amount)}</p>
                      <p className="text-muted-foreground truncate text-xs">
                        {formatDate(p.paid_on)} · {PAYMENT_METHOD[p.method]}
                        {p.reference ? ` · ${p.reference}` : ""}
                      </p>
                    </div>
                    {isAdmin ? (
                      <Button variant="ghost" size="icon" aria-label="Remove payment" onClick={() => setToRemove(p.id)}>
                        <Trash2 />
                      </Button>
                    ) : null}
                  </li>
                ))
              ) : (
                <li className="text-muted-foreground px-3 py-6 text-center text-sm">No payments recorded.</li>
              )}
            </ul>
          </div>
        ) : null}
        <ConfirmDialog
          open={!!toRemove}
          onOpenChange={(o) => !o && setToRemove(null)}
          title="Remove payment?"
          description="The payment is archived and the balance recalculated. This is logged."
          confirmLabel="Remove"
          destructive
          pending={remove.isPending}
          onConfirm={async () => {
            if (!toRemove) return;
            try {
              await remove.mutateAsync(toRemove);
              toast.success("Payment removed");
              setToRemove(null);
            } catch (err) {
              toast.error(errorMessage(err));
            }
          }}
        />
      </SheetContent>
    </Sheet>
  );
}
