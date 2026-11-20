"use client";

import { AlertTriangle, Boxes, ClipboardList, Loader2, Plus } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { type Column, DataTable } from "@/components/data-table";
import { EmptyState } from "@/components/empty-state";
import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { PageSpinner } from "@/components/route-params";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import {
  type StockRow,
  type Txn,
  type TxnCreate,
  useCreateTxn,
  useLedger,
  useMaterials,
  useSetPlans,
  useStock,
  useSuppliers,
  useUploadTxnPhoto,
} from "@/features/materials/api";
import { CameraPanel } from "@/features/materials/camera-panel";
import { useProjectOptions, useTasks } from "@/features/projects/api";
import { ApiError, errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate, formatMoney } from "@/lib/format";
import { todayISO } from "@/lib/forms";
import { t } from "@/lib/i18n";
import { MATERIAL_CATEGORY, MATERIAL_UNIT, TXN_TYPE } from "@/lib/labels";
import { cn } from "@/lib/utils";

const qty = (v: string | number | null | undefined) =>
  v === null || v === undefined ? "—" : new Intl.NumberFormat("en-PK", { maximumFractionDigits: 3 }).format(Number(v));

export function ProjectMaterials({ projectId }: { projectId: string }) {
  const role = useAuth((s) => s.user?.role);
  const canEdit = role === "org_admin" || role === "site_manager";
  const { data: stock, isLoading } = useStock(projectId);
  const [moving, setMoving] = useState<{ open: boolean; materialId?: string; type?: TxnCreate["type"] }>({ open: false });
  const [planning, setPlanning] = useState(false);
  const [page, setPage] = useState(1);
  const [filter, setFilter] = useState("");
  const ledger = useLedger(projectId, page, filter || undefined);

  if (isLoading || !stock) return <PageSpinner />;

  const columns: Column<StockRow>[] = [
    {
      key: "name",
      header: "Material",
      cell: (r) => (
        <div>
          <p className="flex items-center gap-2 font-medium">
            {r.name}
            {r.low_stock ? <Badge variant="destructive">Low</Badge> : null}
            {r.over_plan ? <Badge variant="outline">Over plan</Badge> : null}
          </p>
          <p className="text-muted-foreground text-xs">{MATERIAL_CATEGORY[r.category]}</p>
        </div>
      ),
    },
    {
      key: "balance",
      header: "In stock",
      className: "text-right tabular-nums",
      cell: (r) => (
        <span className={cn("font-semibold", r.low_stock && "text-red-600")}>
          {qty(r.balance)} <span className="text-muted-foreground text-xs font-normal">{MATERIAL_UNIT[r.unit]}</span>
        </span>
      ),
    },
    { key: "received", header: "Received", hideOnMobile: true, className: "text-right tabular-nums", cell: (r) => qty(r.received_qty) },
    {
      key: "used",
      header: "Used / planned",
      hideOnMobile: true,
      className: "text-right tabular-nums",
      cell: (r) => (
        <span>
          {qty(r.consumed_qty)} / {r.planned_qty ? qty(r.planned_qty) : "—"}
          {r.used_pct_of_plan ? <span className="text-muted-foreground text-xs"> ({Number(r.used_pct_of_plan)}%)</span> : null}
        </span>
      ),
    },
    { key: "cost", header: "Cost", hideOnMobile: true, className: "text-right tabular-nums", cell: (r) => formatMoney(r.cost_to_date) },
    ...(canEdit
      ? [
          {
            key: "act",
            header: <span className="sr-only">Actions</span>,
            className: "w-10 text-right",
            cell: (r: StockRow) => (
              <Button size="sm" variant="ghost" onClick={() => setMoving({ open: true, materialId: r.material_id, type: "consumed" })}>
                Use
              </Button>
            ),
          },
        ]
      : []),
  ];

  const ledgerColumns: Column<Txn>[] = [
    { key: "date", header: "Date", cell: (x) => formatDate(x.txn_date) },
    {
      key: "what",
      header: "Movement",
      cell: (x) => (
        <div className="min-w-0">
          <p className="font-medium">
            {TXN_TYPE[x.type]} · {x.material_name}
          </p>
          <p className="text-muted-foreground truncate text-xs">
            {[
              x.supplier_name,
              x.challan_no ? `Challan ${x.challan_no}` : null,
              x.task_name ? `Task: ${x.task_name}` : null,
              x.counterpart_project_code ? `${x.type === "transfer_out" ? "to" : "from"} ${x.counterpart_project_code}` : null,
              x.reason,
              x.note,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
      ),
    },
    {
      key: "qty",
      header: "Qty",
      className: "text-right tabular-nums",
      cell: (x) => (
        <span className={Number(x.signed_quantity) < 0 ? "text-red-600" : "text-emerald-600"}>
          {Number(x.signed_quantity) > 0 ? "+" : ""}
          {qty(x.signed_quantity)} {MATERIAL_UNIT[x.unit]}
        </span>
      ),
    },
    { key: "cost", header: "Value", hideOnMobile: true, className: "text-right tabular-nums", cell: (x) => (x.total_cost ? formatMoney(x.total_cost) : "—") },
  ];

  return (
    <div className="grid gap-5">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat label="Material cost" value={formatMoney(stock.material_cost)} />
        <Stat label="of budget" value={stock.cost_pct_of_budget ? `${Number(stock.cost_pct_of_budget)}%` : "—"} />
        <Stat label="Materials tracked" value={String(stock.rows.length)} />
        <Stat label="Low stock" value={String(stock.low_stock_count)} warn={stock.low_stock_count > 0} />
      </div>

      {canEdit ? <CameraPanel projectId={projectId} /> : null}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Stock</h2>
        {canEdit ? (
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setPlanning(true)}>
              <ClipboardList /> Planned quantities
            </Button>
            <Button onClick={() => setMoving({ open: true, type: "received" })}>
              <Plus /> Record movement
            </Button>
          </div>
        ) : null}
      </div>
      {stock.rows.length === 0 ? (
        <EmptyState
          icon={Boxes}
          title="No materials on this site yet"
          description={canEdit ? "Record the first delivery. Add items to the catalog under Materials if needed." : undefined}
        />
      ) : (
        <DataTable columns={columns} rows={stock.rows} rowKey={(r) => r.material_id} loading={false} />
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Ledger</h2>
        <NativeSelect
          className="w-56"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by material"
        >
          <option value="">All materials</option>
          {stock.rows.map((r) => (
            <option key={r.material_id} value={r.material_id}>
              {r.name}
            </option>
          ))}
        </NativeSelect>
      </div>
      <DataTable
        columns={ledgerColumns}
        rows={ledger.data?.items}
        rowKey={(x) => x.id}
        loading={ledger.isLoading}
        page={page}
        total={ledger.data?.total ?? 0}
        onPageChange={setPage}
        empty="No movements recorded."
      />

      <MovementSheet projectId={projectId} {...moving} onClose={() => setMoving({ open: false })} />
      <PlansDialog projectId={projectId} rows={stock.rows} open={planning} onClose={() => setPlanning(false)} />
    </div>
  );
}

function Stat({ label, value, warn }: { label: string; value: string; warn?: boolean }) {
  return (
    <div className={cn("bg-muted rounded-lg p-3", warn && "bg-red-50 dark:bg-red-950")}>
      <p className="text-muted-foreground flex items-center gap-1 text-xs">
        {warn ? <AlertTriangle className="size-3.5 text-red-600" /> : null}
        {label}
      </p>
      <p className="font-semibold tabular-nums">{value}</p>
    </div>
  );
}

const TYPES: { value: TxnCreate["type"]; label: string }[] = [
  { value: "received", label: "Received" },
  { value: "consumed", label: "Used" },
  { value: "returned", label: "Returned" },
  { value: "transfer", label: "Transfer" },
  { value: "adjusted", label: "Adjust" },
];

function MovementSheet({
  projectId,
  open,
  materialId,
  type: initialType,
  onClose,
}: {
  projectId: string;
  open: boolean;
  materialId?: string;
  type?: TxnCreate["type"];
  onClose: () => void;
}) {
  return (
    <Sheet open={open} onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-md">
        <SheetHeader>
          <SheetTitle>Record movement</SheetTitle>
          <SheetDescription>Deliveries, usage, returns, transfers and stock-count corrections.</SheetDescription>
        </SheetHeader>
        {open ? (
          <MovementForm key={`${materialId}:${initialType}`} projectId={projectId} materialId={materialId} initialType={initialType ?? "received"} onDone={onClose} />
        ) : null}
      </SheetContent>
    </Sheet>
  );
}

function MovementForm({
  projectId,
  materialId,
  initialType,
  onDone,
}: {
  projectId: string;
  materialId?: string;
  initialType: TxnCreate["type"];
  onDone: () => void;
}) {
  const materials = useMaterials();
  const suppliers = useSuppliers();
  const tasks = useTasks(projectId);
  const projects = useProjectOptions();
  const create = useCreateTxn(projectId);
  const upload = useUploadTxnPhoto();
  const fileRef = useRef<HTMLInputElement>(null);
  const [type, setType] = useState<TxnCreate["type"]>(initialType);
  const [form, setForm] = useState({
    material_id: materialId ?? "",
    quantity: "",
    txn_date: todayISO(),
    unit_price: "",
    supplier_id: "",
    challan_no: "",
    task_id: "",
    to_project_id: "",
    direction: "decrease" as "increase" | "decrease",
    reason: "",
    note: "",
  });
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));
  const unit = materials.data?.find((m) => m.id === form.material_id)?.unit;

  const valid =
    form.material_id &&
    /^\d+(\.\d{1,3})?$/.test(form.quantity) &&
    Number(form.quantity) > 0 &&
    form.txn_date &&
    (type !== "transfer" || form.to_project_id) &&
    (type !== "adjusted" || form.reason.trim());

  const submit = async () => {
    setError(null);
    const body: TxnCreate = {
      type,
      material_id: form.material_id,
      quantity: form.quantity,
      txn_date: form.txn_date,
      note: form.note.trim() || null,
      ...(type === "received" || type === "returned"
        ? { unit_price: form.unit_price || null, supplier_id: form.supplier_id || null, challan_no: form.challan_no.trim() || null }
        : {}),
      ...(type === "consumed" ? { task_id: form.task_id || null } : {}),
      ...(type === "transfer" ? { to_project_id: form.to_project_id } : {}),
      ...(type === "adjusted" ? { direction: form.direction, reason: form.reason.trim() } : {}),
    };
    try {
      const rows = await create.mutateAsync(body);
      const photo = fileRef.current?.files?.[0];
      if (photo) await upload.mutateAsync({ id: rows[0].id, file: photo });
      toast.success(`${TYPES.find((x) => x.value === type)?.label} recorded`);
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : errorMessage(err));
    }
  };

  return (
    <div className="grid gap-4 px-4 pb-8">
      <div className="grid grid-cols-5 gap-1" role="radiogroup" aria-label="Movement type">
        {TYPES.map((x) => (
          <button
            key={x.value}
            type="button"
            role="radio"
            aria-checked={type === x.value}
            onClick={() => setType(x.value)}
            className={cn(
              "rounded-lg border px-1 py-2 text-xs font-medium",
              type === x.value ? "bg-primary text-primary-foreground border-primary" : "hover:bg-muted",
            )}
          >
            {x.label}
          </button>
        ))}
      </div>
      {materials.data?.length === 0 ? (
        <p className="text-sm">
          The catalog is empty.{" "}
          <Link href="/materials" className="underline">
            Add materials first
          </Link>
          .
        </p>
      ) : null}
      <FormField label="Material" htmlFor="mv_material">
        <NativeSelect id="mv_material" value={form.material_id} onChange={set("material_id")}>
          <option value="">Select…</option>
          {materials.data?.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name} ({MATERIAL_UNIT[m.unit]})
            </option>
          ))}
        </NativeSelect>
      </FormField>
      <div className="grid grid-cols-2 gap-3">
        <FormField label={`Quantity${unit ? ` (${MATERIAL_UNIT[unit]})` : ""}`} htmlFor="mv_qty">
          <Input id="mv_qty" inputMode="decimal" value={form.quantity} onChange={set("quantity")} />
        </FormField>
        <FormField label="Date" htmlFor="mv_date">
          <Input id="mv_date" type="date" max={todayISO()} value={form.txn_date} onChange={set("txn_date")} />
        </FormField>
      </div>
      {type === "received" || type === "returned" ? (
        <>
          <div className="grid grid-cols-2 gap-3">
            <FormField label="Unit price (PKR)" htmlFor="mv_price" hint={type === "received" ? "Blank = catalog price" : "Blank = average cost"}>
              <Input id="mv_price" inputMode="decimal" value={form.unit_price} onChange={set("unit_price")} />
            </FormField>
            <FormField label="Challan no." htmlFor="mv_challan">
              <Input id="mv_challan" value={form.challan_no} onChange={set("challan_no")} />
            </FormField>
          </div>
          <FormField label="Supplier" htmlFor="mv_supplier">
            <NativeSelect id="mv_supplier" value={form.supplier_id} onChange={set("supplier_id")}>
              <option value="">—</option>
              {suppliers.data?.items.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </NativeSelect>
          </FormField>
        </>
      ) : null}
      {type === "consumed" ? (
        <FormField label="For task (optional)" htmlFor="mv_task">
          <NativeSelect id="mv_task" value={form.task_id} onChange={set("task_id")}>
            <option value="">—</option>
            {tasks.data?.map((tk) => (
              <option key={tk.id} value={tk.id}>
                {tk.name}
              </option>
            ))}
          </NativeSelect>
        </FormField>
      ) : null}
      {type === "transfer" ? (
        <FormField label="To project" htmlFor="mv_to">
          <NativeSelect id="mv_to" value={form.to_project_id} onChange={set("to_project_id")}>
            <option value="">Select…</option>
            {projects.data?.items
              .filter((p) => p.id !== projectId)
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {p.code} · {p.name}
                </option>
              ))}
          </NativeSelect>
        </FormField>
      ) : null}
      {type === "adjusted" ? (
        <div className="grid grid-cols-2 gap-3">
          <FormField label="Direction" htmlFor="mv_dir">
            <NativeSelect id="mv_dir" value={form.direction} onChange={set("direction")}>
              <option value="decrease">Decrease (loss, damage)</option>
              <option value="increase">Increase (count found more)</option>
            </NativeSelect>
          </FormField>
          <FormField label="Reason" htmlFor="mv_reason">
            <Input id="mv_reason" placeholder="e.g. bags torn in rain" value={form.reason} onChange={set("reason")} />
          </FormField>
        </div>
      ) : null}
      <FormField label="Note" htmlFor="mv_note">
        <Input id="mv_note" value={form.note} onChange={set("note")} />
      </FormField>
      <FormField label="Photo (optional)" htmlFor="mv_photo" hint="Delivery challan or the material on site">
        <Input id="mv_photo" ref={fileRef} type="file" accept="image/*" capture="environment" />
      </FormField>
      {error ? <p className="text-destructive text-sm">{error}</p> : null}
      <Button disabled={!valid || create.isPending || upload.isPending} onClick={submit}>
        {create.isPending || upload.isPending ? <Loader2 className="animate-spin" /> : null}
        Save
      </Button>
    </div>
  );
}

function PlansDialog({ projectId, rows, open, onClose }: { projectId: string; rows: StockRow[]; open: boolean; onClose: () => void }) {
  const materials = useMaterials();
  const save = useSetPlans(projectId);
  const [draft, setDraft] = useState<Record<string, { planned: string; reorder: string }>>({});
  const value = (id: string, catalogReorder: string | null | undefined) => {
    const r = rows.find((x) => x.material_id === id);
    // effective reorder level = project override, else catalog default; show only the override
    const override =
      r?.reorder_level != null && Number(r.reorder_level) !== Number(catalogReorder ?? Number.NaN) ? String(Number(r.reorder_level)) : "";
    return draft[id] ?? { planned: r?.planned_qty ? String(Number(r.planned_qty)) : "", reorder: override };
  };
  const num = /^\d+(\.\d{1,3})?$/;

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setDraft({});
          onClose();
        }
      }}
    >
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Planned quantities</DialogTitle>
          <DialogDescription>From the bill of quantities. Used vs planned and low-stock alerts are based on these.</DialogDescription>
        </DialogHeader>
        <div className="max-h-[55vh] overflow-y-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-muted-foreground text-left text-xs">
                <th className="py-1">Material</th>
                <th className="py-1">Planned</th>
                <th className="py-1">Reorder below</th>
              </tr>
            </thead>
            <tbody>
              {materials.data?.map((m) => {
                const v = value(m.id, m.reorder_level);
                return (
                  <tr key={m.id} className="border-t">
                    <td className="py-1.5 pr-2">
                      {m.name} <span className="text-muted-foreground text-xs">{MATERIAL_UNIT[m.unit]}</span>
                    </td>
                    <td className="py-1.5 pr-2">
                      <Input inputMode="decimal" value={v.planned} onChange={(e) => setDraft((d) => ({ ...d, [m.id]: { ...v, planned: e.target.value } }))} />
                    </td>
                    <td className="py-1.5">
                      <Input
                        inputMode="decimal"
                        placeholder={m.reorder_level ? String(Number(m.reorder_level)) : ""}
                        value={v.reorder}
                        onChange={(e) => setDraft((d) => ({ ...d, [m.id]: { ...v, reorder: e.target.value } }))}
                      />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button
            disabled={save.isPending || Object.keys(draft).length === 0}
            onClick={async () => {
              const items = Object.entries(draft).map(([material_id, v]) => ({
                material_id,
                planned_qty: num.test(v.planned) ? v.planned : null,
                reorder_level: num.test(v.reorder) ? v.reorder : null,
              }));
              try {
                await save.mutateAsync(items);
                toast.success("Plan saved");
                setDraft({});
                onClose();
              } catch (err) {
                toast.error(errorMessage(err));
              }
            }}
          >
            {save.isPending ? <Loader2 className="animate-spin" /> : null}
            {t("common.save")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
