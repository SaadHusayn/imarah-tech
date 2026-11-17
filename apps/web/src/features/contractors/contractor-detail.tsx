"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, KeyRound, Loader2, Pencil, Plus } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { CopySecret } from "@/components/copy-secret";
import { FormField } from "@/components/form-field";
import { PageSpinner } from "@/components/route-params";
import { DetailRow, StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { type Contract, useContractor, useContracts, useCreateContractorLogin } from "@/features/contractors/api";
import { ContractorFormDialog } from "@/features/contractors/contractor-form-dialog";
import { ContractDialog, ContractsTable, PaymentsSheet } from "@/features/contractors/contracts-ui";
import { useWorkers } from "@/features/workers/api";
import { WorkersTable } from "@/features/workers/workers-table";
import { useAuth } from "@/lib/auth/store";
import { formatMoney } from "@/lib/format";
import { handleFormError } from "@/lib/forms";
import { t } from "@/lib/i18n";

export function ContractorDetail({ contractorId }: { contractorId: string }) {
  const role = useAuth((s) => s.user?.role);
  const isAdmin = role === "org_admin";
  const canManage = isAdmin || role === "site_manager";
  const { data: c, isLoading, error } = useContractor(contractorId);
  const contracts = useContracts({ contractor_id: contractorId });
  const [workersPage, setWorkersPage] = useState(1);
  const workers = useWorkers({ page: workersPage, contractor_id: contractorId });
  const [editing, setEditing] = useState(false);
  const [contractDialog, setContractDialog] = useState<{ open: boolean; contract?: Contract }>({ open: false });
  const [payments, setPayments] = useState<Contract | null>(null);
  const [loginOpen, setLoginOpen] = useState(false);

  if (isLoading) return <PageSpinner />;
  if (error || !c) {
    return (
      <div className="py-16 text-center">
        <p className="font-medium">Contractor not found</p>
      </div>
    );
  }
  const totals = (contracts.data?.items ?? []).reduce(
    (s, k) => ({ agreed: s.agreed + Number(k.agreed_amount), paid: s.paid + Number(k.paid_amount) }),
    { agreed: 0, paid: 0 },
  );

  return (
    <>
      {canManage ? (
        <Link href="/contractors" className="text-muted-foreground hover:text-foreground mb-2 inline-flex items-center gap-1 text-sm">
          <ArrowLeft className="size-4" /> Contractors
        </Link>
      ) : null}
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{c.company_name ?? c.name}</h1>
            <StatusBadge status={c.status} labels={{ active: "Active", inactive: "Inactive" }} />
          </div>
          <p className="text-muted-foreground text-sm">
            {c.company_name ? `Contact: ${c.name}` : "Individual contractor"}
            {c.trade_specialty ? ` · ${c.trade_specialty}` : ""}
          </p>
        </div>
        {canManage ? (
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => setEditing(true)}>
              <Pencil /> Edit
            </Button>
            {isAdmin && !c.login_email ? (
              <Button variant="outline" onClick={() => setLoginOpen(true)}>
                <KeyRound /> Create login
              </Button>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="mb-6 grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Details</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="divide-y">
              <DetailRow label="CNIC">{c.cnic}</DetailRow>
              <DetailRow label="NTN">{c.ntn}</DetailRow>
              <DetailRow label="Phone">{c.phone}</DetailRow>
              <DetailRow label="Email">{c.email}</DetailRow>
              <DetailRow label="Address">{c.address}</DetailRow>
              <DetailRow label="App login">{c.login_email}</DetailRow>
            </dl>
          </CardContent>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Ledger</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-3 gap-3 text-center">
            {[
              ["Agreed", totals.agreed],
              ["Paid", totals.paid],
              ["Balance", totals.agreed - totals.paid],
            ].map(([l, v]) => (
              <div key={l} className="bg-muted rounded-lg p-3">
                <p className="text-muted-foreground text-xs">{l}</p>
                <p className="font-semibold tabular-nums sm:text-lg">{formatMoney(v)}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <section className="mb-8">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold">Contracts</h2>
          {canManage ? (
            <Button size="sm" onClick={() => setContractDialog({ open: true })}>
              <Plus /> New contract
            </Button>
          ) : null}
        </div>
        <ContractsTable
          contracts={contracts.data?.items}
          loading={contracts.isLoading}
          show="project"
          onEdit={canManage ? (k) => setContractDialog({ open: true, contract: k }) : undefined}
          onPayments={setPayments}
        />
      </section>

      <section>
        <h2 className="mb-3 font-semibold">Crew ({workers.data?.total ?? 0})</h2>
        <WorkersTable
          rows={workers.data?.items}
          loading={workers.isLoading}
          page={workersPage}
          total={workers.data?.total ?? 0}
          onPageChange={setWorkersPage}
          empty="No workers registered under this contractor."
        />
      </section>

      <ContractorFormDialog open={editing} onClose={() => setEditing(false)} contractor={c} />
      <ContractDialog
        open={contractDialog.open}
        contract={contractDialog.contract}
        fixedContractorId={contractorId}
        onClose={() => setContractDialog({ open: false })}
      />
      <PaymentsSheet contract={payments} onClose={() => setPayments(null)} />
      <CreateLoginDialog contractorId={contractorId} defaultEmail={c.email ?? ""} open={loginOpen} onClose={() => setLoginOpen(false)} />
    </>
  );
}

const loginSchema = z.object({ email: z.email("Enter a valid email") });

function CreateLoginDialog({
  contractorId,
  defaultEmail,
  open,
  onClose,
}: {
  contractorId: string;
  defaultEmail: string;
  open: boolean;
  onClose: () => void;
}) {
  const create = useCreateContractorLogin(contractorId);
  const [temp, setTemp] = useState<{ email: string; password: string } | null>(null);
  const form = useForm<z.infer<typeof loginSchema>>({ resolver: zodResolver(loginSchema) });
  useEffect(() => {
    if (open) form.reset({ email: defaultEmail });
  }, [open, defaultEmail, form]);
  const close = () => {
    setTemp(null);
    onClose();
  };

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      const res = await create.mutateAsync({ email: v.email });
      setTemp({ email: res.user.email, password: res.temp_password });
    } catch (err) {
      handleFormError(form, err, { EMAIL_TAKEN: "email" });
    }
  });

  return (
    <Dialog open={open} onOpenChange={(o) => !o && close()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{temp ? "Login created" : "Create contractor login"}</DialogTitle>
          <DialogDescription>
            {temp
              ? `Share this temporary password with ${temp.email}. It is shown once; they must change it at first sign-in.`
              : "The contractor will see only their own workers, contracts and payments."}
          </DialogDescription>
        </DialogHeader>
        {temp ? (
          <>
            <CopySecret value={temp.password} />
            <DialogFooter>
              <Button onClick={close}>Done</Button>
            </DialogFooter>
          </>
        ) : (
          <form onSubmit={onSubmit} className="grid gap-4" noValidate>
            <FormField label={t("auth.email")} htmlFor="ctl_email" error={form.formState.errors.email?.message}>
              <Input id="ctl_email" type="email" {...form.register("email")} />
            </FormField>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={close}>
                {t("common.cancel")}
              </Button>
              <Button type="submit" disabled={create.isPending}>
                {create.isPending ? <Loader2 className="animate-spin" /> : null}
                {t("common.create")}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
