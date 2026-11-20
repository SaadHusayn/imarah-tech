"use client";

import { Boxes, Loader2, Pencil, Plus, Truck } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { type Column, DataTable } from "@/components/data-table";
import { EmptyState } from "@/components/empty-state";
import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { type Material, type Supplier, useMaterials, useSaveMaterial, useSaveSupplier, useSuppliers } from "@/features/materials/api";
import { ApiError, errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatMoney } from "@/lib/format";
import { t } from "@/lib/i18n";
import { MATERIAL_CATEGORY, MATERIAL_UNIT, entries } from "@/lib/labels";
import { cn } from "@/lib/utils";

export default function MaterialsPage() {
  const role = useAuth((s) => s.user?.role);
  const canEdit = role === "org_admin" || role === "site_manager";
  const [tab, setTab] = useState<"materials" | "suppliers">("materials");
  const [editMaterial, setEditMaterial] = useState<{ open: boolean; m?: Material }>({ open: false });
  const [editSupplier, setEditSupplier] = useState<{ open: boolean; s?: Supplier }>({ open: false });
  const materials = useMaterials();
  const suppliers = useSuppliers();

  const mCols: Column<Material>[] = [
    { key: "name", header: "Material", cell: (m) => <span className="font-medium">{m.name}</span> },
    { key: "cat", header: "Category", cell: (m) => MATERIAL_CATEGORY[m.category] },
    { key: "unit", header: "Unit", cell: (m) => MATERIAL_UNIT[m.unit] },
    { key: "price", header: "Default price", hideOnMobile: true, className: "text-right tabular-nums", cell: (m) => formatMoney(m.default_unit_price) },
    {
      key: "reorder",
      header: "Reorder below",
      hideOnMobile: true,
      className: "text-right tabular-nums",
      cell: (m) => (m.reorder_level ? Number(m.reorder_level) : "—"),
    },
    {
      key: "cv",
      header: "Camera label",
      hideOnMobile: true,
      cell: (m) =>
        m.cv_label ? (
          <span>
            {m.cv_label}
            {Number(m.cv_units_per_item) !== 1 ? <span className="text-muted-foreground text-xs"> · {Number(m.cv_units_per_item)} per item</span> : null}
          </span>
        ) : (
          "—"
        ),
    },
    ...(canEdit
      ? [
          {
            key: "edit",
            header: <span className="sr-only">Edit</span>,
            className: "w-10",
            cell: (m: Material) => (
              <Button variant="ghost" size="icon" aria-label={`Edit ${m.name}`} onClick={() => setEditMaterial({ open: true, m })}>
                <Pencil />
              </Button>
            ),
          },
        ]
      : []),
  ];
  const sCols: Column<Supplier>[] = [
    { key: "name", header: "Supplier", cell: (s) => <span className="font-medium">{s.name}</span> },
    { key: "contact", header: "Contact", cell: (s) => [s.contact_person, s.phone].filter(Boolean).join(" · ") || "—" },
    { key: "address", header: "Address", hideOnMobile: true, cell: (s) => s.address ?? "—" },
    ...(canEdit
      ? [
          {
            key: "edit",
            header: <span className="sr-only">Edit</span>,
            className: "w-10",
            cell: (s: Supplier) => (
              <Button variant="ghost" size="icon" aria-label={`Edit ${s.name}`} onClick={() => setEditSupplier({ open: true, s })}>
                <Pencil />
              </Button>
            ),
          },
        ]
      : []),
  ];

  return (
    <>
      <PageHeader
        title="Materials"
        description="Organization-wide catalog and suppliers. Stock is tracked per project."
        actions={
          canEdit ? (
            <Button onClick={() => (tab === "materials" ? setEditMaterial({ open: true }) : setEditSupplier({ open: true }))}>
              <Plus /> {tab === "materials" ? "New material" : "New supplier"}
            </Button>
          ) : null
        }
      />
      <div className="mb-4 flex gap-1 border-b">
        {(["materials", "suppliers"] as const).map((x) => (
          <button
            key={x}
            type="button"
            onClick={() => setTab(x)}
            className={cn(
              "-mb-px border-b-2 px-3 py-2 text-sm capitalize",
              tab === x ? "border-primary font-medium" : "text-muted-foreground border-transparent",
            )}
          >
            {x}
          </button>
        ))}
      </div>
      {tab === "materials" ? (
        <DataTable
          columns={mCols}
          rows={materials.data}
          rowKey={(m) => m.id}
          loading={materials.isLoading}
          empty={<EmptyState icon={Boxes} title="No materials yet" description="Add cement, steel, bricks… with their unit." />}
        />
      ) : (
        <DataTable
          columns={sCols}
          rows={suppliers.data?.items}
          rowKey={(s) => s.id}
          loading={suppliers.isLoading}
          empty={<EmptyState icon={Truck} title="No suppliers yet" />}
        />
      )}
      <MaterialDialog {...editMaterial} onClose={() => setEditMaterial({ open: false })} />
      <SupplierDialog {...editSupplier} onClose={() => setEditSupplier({ open: false })} />
    </>
  );
}

function MaterialDialog({ open, m, onClose }: { open: boolean; m?: Material; onClose: () => void }) {
  const save = useSaveMaterial();
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{m ? "Edit material" : "New material"}</DialogTitle>
        </DialogHeader>
        {open ? <MaterialForm key={m?.id ?? "new"} m={m} pending={save.isPending} onCancel={onClose} onSave={async (body) => {
          try {
            await save.mutateAsync({ id: m?.id, body });
            toast.success(m ? "Material updated" : "Material added");
            onClose();
          } catch (err) {
            return err instanceof ApiError ? err.message : errorMessage(err);
          }
        }} /> : null}
      </DialogContent>
    </Dialog>
  );
}

const CV_LABELS = ["cement bags", "bricks", "concrete blocks", "steel rebar", "sand"];

function MaterialForm({
  m,
  pending,
  onCancel,
  onSave,
}: {
  m?: Material;
  pending: boolean;
  onCancel: () => void;
  onSave: (b: {
    name: string;
    category: Material["category"];
    unit: Material["unit"];
    default_unit_price: string | null;
    reorder_level: string | null;
    cv_label: string | null;
    cv_units_per_item: string | null;
  }) => Promise<string | void>;
}) {
  const [f, setF] = useState({
    name: m?.name ?? "",
    category: m?.category ?? "cement",
    unit: m?.unit ?? "bag",
    price: m?.default_unit_price ? String(Number(m.default_unit_price)) : "",
    reorder: m?.reorder_level ? String(Number(m.reorder_level)) : "",
    cvLabel: m?.cv_label ?? "",
    perItem: m?.cv_units_per_item ? String(Number(m.cv_units_per_item)) : "1",
  });
  const [error, setError] = useState<string | null>(null);
  const num = (v: string) => v === "" || /^\d+(\.\d{1,3})?$/.test(v);
  const valid = f.name.trim() && num(f.price) && num(f.reorder) && num(f.perItem) && Number(f.perItem) > 0;
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <FormField label="Name" htmlFor="m_name" className="sm:col-span-2" error={error ?? undefined}>
        <Input id="m_name" placeholder="e.g. OPC Cement 50kg" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
      </FormField>
      <FormField label="Category" htmlFor="m_cat">
        <NativeSelect id="m_cat" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value as Material["category"] })}>
          {entries(MATERIAL_CATEGORY).map(([k, l]) => (
            <option key={k} value={k}>
              {l}
            </option>
          ))}
        </NativeSelect>
      </FormField>
      <FormField label="Unit" htmlFor="m_unit">
        <NativeSelect id="m_unit" value={f.unit} onChange={(e) => setF({ ...f, unit: e.target.value as Material["unit"] })}>
          {entries(MATERIAL_UNIT).map(([k, l]) => (
            <option key={k} value={k}>
              {l}
            </option>
          ))}
        </NativeSelect>
      </FormField>
      <FormField label="Default price (PKR per unit)" htmlFor="m_price">
        <Input id="m_price" inputMode="decimal" value={f.price} onChange={(e) => setF({ ...f, price: e.target.value })} />
      </FormField>
      <FormField label="Reorder below" htmlFor="m_reorder" hint="Low-stock warning level">
        <Input id="m_reorder" inputMode="decimal" value={f.reorder} onChange={(e) => setF({ ...f, reorder: e.target.value })} />
      </FormField>
      <FormField label="Camera label" htmlFor="m_cv" hint="What the materials camera calls it, e.g. cement bags, bricks, steel rebar">
        <Input id="m_cv" list="cv-labels" maxLength={60} value={f.cvLabel} onChange={(e) => setF({ ...f, cvLabel: e.target.value })} />
        <datalist id="cv-labels">
          {CV_LABELS.map((l) => (
            <option key={l} value={l} />
          ))}
        </datalist>
      </FormField>
      <FormField label="Units per camera item" htmlFor="m_per" hint={`How many ${MATERIAL_UNIT[f.unit]} one counted item is`}>
        <Input id="m_per" inputMode="decimal" value={f.perItem} onChange={(e) => setF({ ...f, perItem: e.target.value })} />
      </FormField>
      <DialogFooter className="sm:col-span-2">
        <Button variant="outline" onClick={onCancel}>
          {t("common.cancel")}
        </Button>
        <Button
          disabled={!valid || pending}
          onClick={async () => {
            const err = await onSave({
              name: f.name.trim(),
              category: f.category,
              unit: f.unit,
              default_unit_price: f.price || null,
              reorder_level: f.reorder || null,
              cv_label: f.cvLabel.trim() || null,
              cv_units_per_item: f.perItem || null,
            });
            setError(err ?? null);
          }}
        >
          {pending ? <Loader2 className="animate-spin" /> : null}
          {t("common.save")}
        </Button>
      </DialogFooter>
    </div>
  );
}

function SupplierDialog({ open, s, onClose }: { open: boolean; s?: Supplier; onClose: () => void }) {
  const save = useSaveSupplier();
  const [f, setF] = useState({ name: "", contact_person: "", phone: "", address: "" });
  const [loadedFor, setLoadedFor] = useState<string | null>(null);
  const key = open ? (s?.id ?? "new") : null;
  if (key !== loadedFor) {
    setLoadedFor(key);
    setF({ name: s?.name ?? "", contact_person: s?.contact_person ?? "", phone: s?.phone ?? "", address: s?.address ?? "" });
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{s ? "Edit supplier" : "New supplier"}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Name" htmlFor="s_name" className="sm:col-span-2">
            <Input id="s_name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
          </FormField>
          <FormField label="Contact person" htmlFor="s_contact">
            <Input id="s_contact" value={f.contact_person} onChange={(e) => setF({ ...f, contact_person: e.target.value })} />
          </FormField>
          <FormField label="Phone" htmlFor="s_phone">
            <Input id="s_phone" type="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} />
          </FormField>
          <FormField label="Address" htmlFor="s_address" className="sm:col-span-2">
            <Input id="s_address" value={f.address} onChange={(e) => setF({ ...f, address: e.target.value })} />
          </FormField>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button
            disabled={!f.name.trim() || save.isPending}
            onClick={async () => {
              try {
                await save.mutateAsync({
                  id: s?.id,
                  body: {
                    name: f.name.trim(),
                    contact_person: f.contact_person || null,
                    phone: f.phone || null,
                    address: f.address || null,
                  },
                });
                toast.success(s ? "Supplier updated" : "Supplier added");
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
