"use client";

import { FileText, Loader2, MoreHorizontal, Pencil, Trash2, Upload, Users } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { type Column, DataTable } from "@/components/data-table";
import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import {
  type Policy,
  type PolicyCreate,
  openFile,
  useArchivePolicy,
  useCoveredWorkers,
  useSavePolicy,
  useSetCoveredWorkers,
  useUploadPolicyDoc,
} from "@/features/insurance/api";
import { useProjectOptions } from "@/features/projects/api";
import { useWorkers } from "@/features/workers/api";
import { errorMessage } from "@/lib/api/client";
import { formatDate, formatMoney } from "@/lib/format";
import { t } from "@/lib/i18n";
import { POLICY_STATUS, POLICY_TYPE, entries } from "@/lib/labels";

export function PoliciesTable({
  policies,
  loading,
  showTarget = true,
  empty,
  onEdit,
}: {
  policies: Policy[] | undefined;
  loading: boolean;
  showTarget?: boolean;
  empty?: React.ReactNode;
  onEdit: (p: Policy) => void;
}) {
  const archive = useArchivePolicy();
  const upload = useUploadPolicyDoc();
  const fileRef = useRef<HTMLInputElement>(null);
  const [uploadFor, setUploadFor] = useState<string | null>(null);
  const [covering, setCovering] = useState<Policy | null>(null);
  const [removing, setRemoving] = useState<Policy | null>(null);

  const columns: Column<Policy>[] = [
    {
      key: "policy",
      header: "Policy",
      cell: (p) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{POLICY_TYPE[p.policy_type]}</p>
          <p className="text-muted-foreground truncate text-xs">
            {p.provider} · {p.policy_number}
          </p>
        </div>
      ),
    },
    ...(showTarget
      ? [
          {
            key: "target",
            header: "Covers",
            cell: (p: Policy) =>
              p.scope === "worker" ? (
                <Link href={`/workers/${p.worker_id}`} className="hover:underline">
                  {p.worker_name}
                </Link>
              ) : (
                <Link href={`/projects/${p.project_id}/insurance`} className="hover:underline">
                  {p.project_code} {p.covered_worker_count ? `· ${p.covered_worker_count} workers` : "· site"}
                </Link>
              ),
          },
        ]
      : []),
    {
      key: "dates",
      header: "Valid",
      hideOnMobile: true,
      className: "text-sm",
      cell: (p) => (
        <span>
          {formatDate(p.start_date)} → {formatDate(p.end_date)}
        </span>
      ),
    },
    { key: "cover", header: "Coverage", hideOnMobile: true, className: "text-right tabular-nums", cell: (p) => formatMoney(p.coverage_amount) },
    {
      key: "status",
      header: "Status",
      cell: (p) => (
        <span className="flex flex-col gap-0.5">
          <StatusBadge status={p.status} labels={POLICY_STATUS} />
          {p.status === "expiring_soon" ? <span className="text-muted-foreground text-xs">{p.days_to_expiry} days left</span> : null}
        </span>
      ),
    },
    {
      key: "actions",
      header: <span className="sr-only">{t("common.actions")}</span>,
      className: "w-10 text-right",
      cell: (p) => (
        <DropdownMenu>
          <DropdownMenuTrigger render={<Button variant="ghost" size="icon" aria-label="Policy actions" />}>
            <MoreHorizontal />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-48">
            {p.document_file_id ? (
              <DropdownMenuItem onClick={() => openFile(p.document_file_id!).catch((e) => toast.error(errorMessage(e)))}>
                <FileText /> View document
              </DropdownMenuItem>
            ) : null}
            {p.can_edit ? (
              <>
                <DropdownMenuItem
                  onClick={() => {
                    setUploadFor(p.id);
                    fileRef.current?.click();
                  }}
                >
                  <Upload /> {p.document_file_id ? "Replace document" : "Upload document"}
                </DropdownMenuItem>
                {p.scope === "project" ? (
                  <DropdownMenuItem onClick={() => setCovering(p)}>
                    <Users /> Covered workers
                  </DropdownMenuItem>
                ) : null}
                <DropdownMenuItem onClick={() => onEdit(p)}>
                  <Pencil /> {t("common.edit")}
                </DropdownMenuItem>
                <DropdownMenuItem variant="destructive" onClick={() => setRemoving(p)}>
                  <Trash2 /> Remove
                </DropdownMenuItem>
              </>
            ) : null}
          </DropdownMenuContent>
        </DropdownMenu>
      ),
    },
  ];

  return (
    <>
      <input
        ref={fileRef}
        type="file"
        accept="application/pdf,image/*"
        className="hidden"
        onChange={async (e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f || !uploadFor) return;
          try {
            await upload.mutateAsync({ id: uploadFor, file: f });
            toast.success("Document uploaded");
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }}
      />
      <DataTable columns={columns} rows={policies} rowKey={(p) => p.id} loading={loading} empty={empty ?? "No policies."} />
      <CoveredWorkersDialog policy={covering} onClose={() => setCovering(null)} />
      <ConfirmDialog
        open={!!removing}
        onOpenChange={(o) => !o && setRemoving(null)}
        title="Remove policy?"
        description="The policy is archived and no longer counts as coverage."
        confirmLabel="Remove"
        destructive
        pending={archive.isPending}
        onConfirm={async () => {
          if (!removing) return;
          try {
            await archive.mutateAsync(removing.id);
            toast.success("Policy removed");
            setRemoving(null);
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }}
      />
    </>
  );
}

export function PolicyDialog({
  open,
  onClose,
  policy,
  fixed,
}: {
  open: boolean;
  onClose: () => void;
  policy?: Policy;
  fixed?: { scope: "worker"; worker_id: string } | { scope: "project"; project_id: string };
}) {
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{policy ? "Edit policy" : "New insurance policy"}</DialogTitle>
          <DialogDescription>Upload the policy document from the list after saving.</DialogDescription>
        </DialogHeader>
        {open ? <PolicyForm key={policy?.id ?? "new"} policy={policy} fixed={fixed} onDone={onClose} /> : null}
      </DialogContent>
    </Dialog>
  );
}

function PolicyForm({
  policy,
  fixed,
  onDone,
}: {
  policy?: Policy;
  fixed?: { scope: "worker"; worker_id: string } | { scope: "project"; project_id: string };
  onDone: () => void;
}) {
  const save = useSavePolicy();
  const projects = useProjectOptions();
  const [workerQ, setWorkerQ] = useState("");
  const workers = useWorkers({ page: 1, q: workerQ, status: "active" });
  const [f, setF] = useState({
    scope: policy?.scope ?? fixed?.scope ?? "worker",
    worker_id: policy?.worker_id ?? (fixed?.scope === "worker" ? fixed.worker_id : ""),
    project_id: policy?.project_id ?? (fixed?.scope === "project" ? fixed.project_id : ""),
    policy_type: policy?.policy_type ?? "accident",
    provider: policy?.provider ?? "",
    policy_number: policy?.policy_number ?? "",
    coverage: policy?.coverage_amount ? String(Number(policy.coverage_amount)) : "",
    premium: policy?.premium_amount ? String(Number(policy.premium_amount)) : "",
    start_date: policy?.start_date ?? "",
    end_date: policy?.end_date ?? "",
    notes: policy?.notes ?? "",
  });
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF((x) => ({ ...x, [k]: e.target.value }));
  const money = (v: string) => v === "" || /^\d+(\.\d{1,2})?$/.test(v);
  const valid =
    f.provider.trim() &&
    f.policy_number.trim() &&
    f.start_date &&
    f.end_date &&
    f.end_date >= f.start_date &&
    money(f.coverage) &&
    money(f.premium) &&
    (f.scope === "worker" ? f.worker_id : f.project_id);

  const submit = async () => {
    setError(null);
    const common = {
      policy_type: f.policy_type,
      provider: f.provider.trim(),
      policy_number: f.policy_number.trim(),
      coverage_amount: f.coverage || null,
      premium_amount: f.premium || null,
      start_date: f.start_date,
      end_date: f.end_date,
      notes: f.notes.trim() || null,
    };
    try {
      if (policy) await save.mutateAsync({ id: policy.id, body: common });
      else {
        const body: PolicyCreate = {
          ...common,
          scope: f.scope,
          worker_id: f.scope === "worker" ? f.worker_id : null,
          project_id: f.scope === "project" ? f.project_id : null,
        };
        await save.mutateAsync({ body });
      }
      toast.success(policy ? "Policy updated" : "Policy added");
      onDone();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <div className="grid max-h-[70vh] gap-4 overflow-y-auto px-0.5 sm:grid-cols-2">
      {!policy && !fixed ? (
        <FormField label="Covers" htmlFor="pol_scope" className="sm:col-span-2">
          <NativeSelect id="pol_scope" value={f.scope} onChange={set("scope")}>
            <option value="worker">A worker</option>
            <option value="project">A project (site / group policy)</option>
          </NativeSelect>
        </FormField>
      ) : null}
      {!policy && !fixed && f.scope === "worker" ? (
        <>
          <FormField label="Find worker" htmlFor="pol_wq">
            <Input id="pol_wq" placeholder="Name or CNIC" value={workerQ} onChange={(e) => setWorkerQ(e.target.value)} />
          </FormField>
          <FormField label="Worker" htmlFor="pol_worker">
            <NativeSelect id="pol_worker" value={f.worker_id} onChange={set("worker_id")}>
              <option value="">Select…</option>
              {workers.data?.items.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.full_name}
                </option>
              ))}
            </NativeSelect>
          </FormField>
        </>
      ) : null}
      {!policy && !fixed && f.scope === "project" ? (
        <FormField label="Project" htmlFor="pol_project" className="sm:col-span-2">
          <NativeSelect id="pol_project" value={f.project_id} onChange={set("project_id")}>
            <option value="">Select…</option>
            {projects.data?.items.map((p) => (
              <option key={p.id} value={p.id}>
                {p.code} · {p.name}
              </option>
            ))}
          </NativeSelect>
        </FormField>
      ) : null}
      <FormField label="Type" htmlFor="pol_type" className="sm:col-span-2">
        <NativeSelect id="pol_type" value={f.policy_type} onChange={set("policy_type")}>
          {entries(POLICY_TYPE).map(([k, l]) => (
            <option key={k} value={k}>
              {l}
            </option>
          ))}
        </NativeSelect>
      </FormField>
      <FormField label="Provider" htmlFor="pol_provider">
        <Input id="pol_provider" placeholder="e.g. EFU, Jubilee, State Life" value={f.provider} onChange={set("provider")} />
      </FormField>
      <FormField label="Policy number" htmlFor="pol_number">
        <Input id="pol_number" value={f.policy_number} onChange={set("policy_number")} />
      </FormField>
      <FormField label="Start" htmlFor="pol_start">
        <Input id="pol_start" type="date" value={f.start_date} onChange={set("start_date")} />
      </FormField>
      <FormField label="End" htmlFor="pol_end" error={f.start_date && f.end_date && f.end_date < f.start_date ? "Must be after start" : undefined}>
        <Input id="pol_end" type="date" value={f.end_date} onChange={set("end_date")} />
      </FormField>
      <FormField label="Coverage (PKR)" htmlFor="pol_cov">
        <Input id="pol_cov" inputMode="decimal" value={f.coverage} onChange={set("coverage")} />
      </FormField>
      <FormField label="Premium (PKR)" htmlFor="pol_prem">
        <Input id="pol_prem" inputMode="decimal" value={f.premium} onChange={set("premium")} />
      </FormField>
      <FormField label="Notes" htmlFor="pol_notes" className="sm:col-span-2">
        <Input id="pol_notes" value={f.notes} onChange={set("notes")} />
      </FormField>
      {error ? <p className="text-destructive text-sm sm:col-span-2">{error}</p> : null}
      <DialogFooter className="sm:col-span-2">
        <Button variant="outline" onClick={onDone}>
          {t("common.cancel")}
        </Button>
        <Button disabled={!valid || save.isPending} onClick={submit}>
          {save.isPending ? <Loader2 className="animate-spin" /> : null}
          {t("common.save")}
        </Button>
      </DialogFooter>
    </div>
  );
}

function CoveredWorkersDialog({ policy, onClose }: { policy: Policy | null; onClose: () => void }) {
  const covered = useCoveredWorkers(policy?.id ?? null);
  const onSite = useWorkers({ page: 1, project_id: policy?.project_id ?? undefined });
  const save = useSetCoveredWorkers(policy?.id ?? "");
  const [draft, setDraft] = useState<string[] | null>(null);
  const selected = draft ?? covered.data?.map((w) => w.worker_id) ?? [];
  const toggle = (id: string, on: boolean) => setDraft(on ? [...selected, id] : selected.filter((x) => x !== id));
  const people = new Map<string, string>();
  for (const w of covered.data ?? []) people.set(w.worker_id, w.full_name);
  for (const w of onSite.data?.items ?? []) people.set(w.id, w.full_name);

  return (
    <Dialog
      open={!!policy}
      onOpenChange={(o) => {
        if (!o) {
          setDraft(null);
          onClose();
        }
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Covered workers</DialogTitle>
          <DialogDescription>Workers insured under this group policy. Listed: everyone on the project today plus anyone already covered.</DialogDescription>
        </DialogHeader>
        <div className="grid max-h-80 gap-2 overflow-y-auto">
          {[...people.entries()].map(([id, name]) => (
            <label key={id} className="flex items-center gap-3 text-sm">
              <Checkbox checked={selected.includes(id)} onCheckedChange={(c) => toggle(id, !!c)} />
              {name}
            </label>
          ))}
          {people.size === 0 ? <p className="text-muted-foreground text-sm">Nobody is assigned to this project.</p> : null}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button
            disabled={save.isPending || draft === null}
            onClick={async () => {
              try {
                await save.mutateAsync(selected);
                toast.success("Coverage updated");
                setDraft(null);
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
