"use client";

import { Plus } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { type Contract, useContracts } from "@/features/contractors/api";
import { ContractDialog, ContractsTable, PaymentsSheet } from "@/features/contractors/contracts-ui";
import { useAuth } from "@/lib/auth/store";
import { formatMoney } from "@/lib/format";

export function ProjectContracts({ projectId }: { projectId: string }) {
  const role = useAuth((s) => s.user?.role);
  const canEdit = role === "org_admin" || role === "site_manager";
  const { data, isLoading } = useContracts({ project_id: projectId });
  const [dialog, setDialog] = useState<{ open: boolean; contract?: Contract }>({ open: false });
  const [payments, setPayments] = useState<Contract | null>(null);
  const totals = (data?.items ?? []).reduce(
    (s, c) => ({ agreed: s.agreed + Number(c.agreed_amount), paid: s.paid + Number(c.paid_amount) }),
    { agreed: 0, paid: 0 },
  );

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-muted-foreground text-sm">
          Agreed {formatMoney(totals.agreed)} · Paid {formatMoney(totals.paid)} · Balance {formatMoney(totals.agreed - totals.paid)}
        </p>
        {canEdit ? (
          <Button onClick={() => setDialog({ open: true })}>
            <Plus /> New contract
          </Button>
        ) : null}
      </div>
      <ContractsTable
        contracts={data?.items}
        loading={isLoading}
        show="contractor"
        onEdit={canEdit ? (c) => setDialog({ open: true, contract: c }) : undefined}
        onPayments={setPayments}
      />
      <ContractDialog
        open={dialog.open}
        contract={dialog.contract}
        fixedProjectId={projectId}
        onClose={() => setDialog({ open: false })}
      />
      <PaymentsSheet contract={payments} onClose={() => setPayments(null)} />
    </div>
  );
}
