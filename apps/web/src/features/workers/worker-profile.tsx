"use client";

import { Archive, ArrowLeft, Camera, Loader2, Pencil, Plus, ShieldCheck, ShieldOff } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import type { UseFormReturn } from "react-hook-form";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { PageSpinner } from "@/components/route-params";
import { DetailRow, StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  isFull,
  useArchiveWorker,
  useAssignments,
  useEndAssignment,
  useUpdateWorker,
  useUploadWorkerPhoto,
  useWageRates,
  useWorker,
} from "@/features/workers/api";
import { WorkerInsuranceCard } from "@/features/insurance/project-insurance";
import { AdvancesCard } from "@/features/payroll/advances-card";
import { WorkerAvatar } from "@/features/workers/worker-avatar";
import { AssignDialog, WageDialog } from "@/features/workers/worker-dialogs";
import { WorkerForm, type WorkerFormValues } from "@/features/workers/worker-form";
import { errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate, formatMoney } from "@/lib/format";
import { handleFormError, nn, todayISO } from "@/lib/forms";
import { ACCOUNT_TYPE, SKILL, TRADE, WAGE_TYPE, WORKER_STATUS } from "@/lib/labels";

export function WorkerProfile({ workerId }: { workerId: string }) {
  const router = useRouter();
  const role = useAuth((s) => s.user?.role);
  const canEdit = role !== "viewer";
  const { data: worker, isLoading, error } = useWorker(workerId);
  const assignments = useAssignments(workerId);
  const wages = useWageRates(workerId, canEdit);
  const update = useUpdateWorker(workerId);
  const upload = useUploadWorkerPhoto(workerId);
  const archive = useArchiveWorker();
  const endAssignment = useEndAssignment(workerId);
  const [editing, setEditing] = useState(false);
  const [assigning, setAssigning] = useState(false);
  const [wageOpen, setWageOpen] = useState(false);
  const [archiving, setArchiving] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const formRef = useRef<UseFormReturn<WorkerFormValues> | null>(null);

  if (isLoading) return <PageSpinner />;
  if (error || !worker) {
    return (
      <div className="py-16 text-center">
        <p className="font-medium">Worker not found</p>
        <Link href="/workers" className="text-muted-foreground text-sm underline">
          Back to workers
        </Link>
      </div>
    );
  }
  const full = isFull(worker) ? worker : null;
  const current = worker.current_assignment;

  if (editing && full) {
    return (
      <>
        <button onClick={() => setEditing(false)} className="text-muted-foreground hover:text-foreground mb-2 inline-flex items-center gap-1 text-sm">
          <ArrowLeft className="size-4" /> Back to profile
        </button>
        <h1 className="mb-6 text-xl font-semibold">Edit {full.full_name}</h1>
        <div className="max-w-3xl">
          <WorkerForm
            worker={full}
            pending={update.isPending}
            formRef={(f) => (formRef.current = f)}
            onCancel={() => setEditing(false)}
            onSubmit={async (v) => {
              try {
                await update.mutateAsync({
                  full_name: v.full_name,
                  father_name: nn(v.father_name),
                  cnic: v.cnic,
                  phone: nn(v.phone),
                  ...(role === "contractor" ? {} : { contractor_id: nn(v.contractor_id) }),
                  trade: v.trade,
                  skill_level: v.skill_level,
                  join_date: v.join_date,
                  status: v.status,
                  emergency_contact_name: nn(v.emergency_contact_name),
                  emergency_contact_phone: nn(v.emergency_contact_phone),
                  address: nn(v.address),
                  payment_account_type: (nn(v.payment_account_type) as "bank" | "jazzcash" | "easypaisa" | null) ?? null,
                  payment_account_number: nn(v.payment_account_number),
                  biometric_consent: v.biometric_consent,
                });
                toast.success("Worker updated");
                setEditing(false);
              } catch (err) {
                if (formRef.current) handleFormError(formRef.current, err, { CNIC_TAKEN: "cnic" });
              }
            }}
          />
        </div>
      </>
    );
  }

  return (
    <>
      <Link href="/workers" className="text-muted-foreground hover:text-foreground mb-3 inline-flex items-center gap-1 text-sm">
        <ArrowLeft className="size-4" /> Workers
      </Link>
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center">
        <div className="relative w-fit">
          <WorkerAvatar name={worker.full_name} src={full?.photo_url ?? worker.photo_thumb_url} className="size-20" />
          {canEdit ? (
            <>
              <input
                ref={fileRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                capture="user"
                className="hidden"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (!f) return;
                  try {
                    await upload.mutateAsync(f);
                    toast.success("Photo updated");
                  } catch (err) {
                    toast.error(errorMessage(err));
                  }
                }}
              />
              <Button
                size="icon-sm"
                variant="secondary"
                className="absolute -right-1 -bottom-1 rounded-full"
                aria-label="Upload photo"
                disabled={upload.isPending}
                onClick={() => fileRef.current?.click()}
              >
                {upload.isPending ? <Loader2 className="animate-spin" /> : <Camera />}
              </Button>
            </>
          ) : null}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{worker.full_name}</h1>
            <StatusBadge status={worker.status} labels={WORKER_STATUS} />
          </div>
          <p className="text-muted-foreground text-sm">
            {TRADE[worker.trade]} · {SKILL[worker.skill_level]} · {worker.contractor_name ?? "Direct hire"}
          </p>
          {full ? (
            <p className="mt-1 flex items-center gap-1 text-xs">
              {full.biometric_consent ? (
                <>
                  <ShieldCheck className="size-3.5 text-emerald-600" /> Face recognition consent given
                </>
              ) : (
                <>
                  <ShieldOff className="text-muted-foreground size-3.5" /> No face recognition consent
                </>
              )}
            </p>
          ) : null}
        </div>
        {canEdit && full ? (
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setEditing(true)}>
              <Pencil /> Edit
            </Button>
            <Button variant="outline" onClick={() => setArchiving(true)} aria-label="Archive worker">
              <Archive />
            </Button>
          </div>
        ) : null}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {full ? (
          <Card>
            <CardHeader>
              <CardTitle>Details</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="divide-y">
                <DetailRow label="CNIC">
                  <span className="font-mono">{full.cnic}</span>
                </DetailRow>
                <DetailRow label="Father's name">{full.father_name}</DetailRow>
                <DetailRow label="Phone">{full.phone}</DetailRow>
                <DetailRow label="Address">{full.address}</DetailRow>
                <DetailRow label="Joined">{formatDate(full.join_date)}</DetailRow>
                <DetailRow label="Emergency contact">
                  {full.emergency_contact_name || full.emergency_contact_phone
                    ? `${full.emergency_contact_name ?? ""} ${full.emergency_contact_phone ?? ""}`.trim()
                    : null}
                </DetailRow>
                <DetailRow label="Payment account">
                  {full.payment_account_type ? `${ACCOUNT_TYPE[full.payment_account_type]} · ${full.payment_account_number ?? ""}` : null}
                </DetailRow>
              </dl>
            </CardContent>
          </Card>
        ) : null}

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Projects</CardTitle>
            {canEdit && worker.status === "active" ? (
              <Button size="sm" variant="outline" onClick={() => setAssigning(true)}>
                <Plus /> Assign
              </Button>
            ) : null}
          </CardHeader>
          <CardContent>
            {current ? (
              <div className="bg-muted/60 mb-3 flex items-center justify-between gap-2 rounded-lg p-3">
                <div className="min-w-0">
                  <p className="text-muted-foreground text-xs">On site now</p>
                  <Link href={`/projects/${current.project_id}`} className="truncate font-medium hover:underline">
                    {current.project_code} · {current.project_name}
                  </Link>
                  <p className="text-muted-foreground text-xs">since {formatDate(current.start_date)}</p>
                </div>
                {canEdit ? (
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={endAssignment.isPending}
                    onClick={async () => {
                      try {
                        await endAssignment.mutateAsync({ assignmentId: current.assignment_id, end_date: todayISO() });
                        toast.success("Assignment ended today");
                      } catch (err) {
                        toast.error(errorMessage(err));
                      }
                    }}
                  >
                    End today
                  </Button>
                ) : null}
              </div>
            ) : (
              <p className="text-muted-foreground mb-3 text-sm">Not assigned to a project today.</p>
            )}
            <ul className="divide-y text-sm">
              {assignments.data?.map((a) => (
                <li key={a.id} className="flex items-center justify-between gap-2 py-2">
                  <Link href={`/projects/${a.project_id}`} className="truncate hover:underline">
                    {a.project_code} · {a.project_name}
                  </Link>
                  <span className="text-muted-foreground shrink-0 text-xs">
                    {formatDate(a.start_date)} → {a.end_date ? formatDate(a.end_date) : "open"}
                  </span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        {full ? (
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>Wage</CardTitle>
              {canEdit ? (
                <Button size="sm" variant="outline" onClick={() => setWageOpen(true)}>
                  <Plus /> Change wage
                </Button>
              ) : null}
            </CardHeader>
            <CardContent>
              {full.current_wage ? (
                <p className="mb-3 text-lg font-semibold tabular-nums">
                  {formatMoney(full.current_wage.rate)}{" "}
                  <span className="text-muted-foreground text-sm font-normal">{WAGE_TYPE[full.current_wage.wage_type]}</span>
                </p>
              ) : null}
              <ul className="divide-y text-sm">
                {wages.data?.map((r, i) => (
                  <li key={r.id} className="flex items-center justify-between gap-2 py-2">
                    <span className="tabular-nums">
                      {formatMoney(r.rate)} <span className="text-muted-foreground">· {WAGE_TYPE[r.wage_type]}</span>
                      {i === 0 && r.effective_from > todayISO() ? (
                        <Badge variant="outline" className="ml-2">
                          upcoming
                        </Badge>
                      ) : null}
                    </span>
                    <span className="text-muted-foreground text-xs">from {formatDate(r.effective_from)}</span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        ) : null}
      </div>

      {full ? (
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          {(full.contractor_id && role === "contractor") || (!full.contractor_id && (role === "org_admin" || role === "site_manager")) ? (
            <AdvancesCard worker={full} />
          ) : null}
          <WorkerInsuranceCard workerId={full.id} canAdd={role !== "viewer"} />
        </div>
      ) : null}

      <AssignDialog workerId={workerId} workerName={worker.full_name} open={assigning} onClose={() => setAssigning(false)} />
      <WageDialog workerId={workerId} open={wageOpen} onClose={() => setWageOpen(false)} />
      <ConfirmDialog
        open={archiving}
        onOpenChange={setArchiving}
        title={`Archive ${worker.full_name}?`}
        description="Marks the worker as left and ends any open project assignment. Their history stays for payroll and reports."
        confirmLabel="Archive"
        destructive
        pending={archive.isPending}
        onConfirm={async () => {
          try {
            await archive.mutateAsync(workerId);
            toast.success("Worker archived");
            router.replace("/workers");
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }}
      />
    </>
  );
}
