"use client";

import { Plus, ShieldCheck } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/empty-state";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { type Policy, type PolicyStatus, usePolicies } from "@/features/insurance/api";
import { PoliciesTable, PolicyDialog } from "@/features/insurance/policies-ui";
import { useAuth } from "@/lib/auth/store";
import { POLICY_STATUS, entries } from "@/lib/labels";

export default function InsurancePage() {
  const role = useAuth((s) => s.user?.role);
  const canAdd = role !== "viewer";
  const [scope, setScope] = useState<"" | Policy["scope"]>("");
  const [status, setStatus] = useState<"" | PolicyStatus>("");
  const [dialog, setDialog] = useState<{ open: boolean; policy?: Policy }>({ open: false });
  const { data, isLoading } = usePolicies({ scope: scope || undefined, status: status || undefined });

  return (
    <>
      <PageHeader
        title="Insurance"
        description="Worker and site policies, with expiry tracking."
        actions={
          canAdd ? (
            <Button onClick={() => setDialog({ open: true })}>
              <Plus /> New policy
            </Button>
          ) : null
        }
      />
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <NativeSelect className="sm:w-48" value={scope} onChange={(e) => setScope(e.target.value as typeof scope)} aria-label="Scope">
          <option value="">Workers &amp; projects</option>
          <option value="worker">Worker policies</option>
          <option value="project">Project policies</option>
        </NativeSelect>
        <NativeSelect className="sm:w-48" value={status} onChange={(e) => setStatus(e.target.value as typeof status)} aria-label="Status">
          <option value="">Any status</option>
          {entries(POLICY_STATUS).map(([k, l]) => (
            <option key={k} value={k}>
              {l}
            </option>
          ))}
        </NativeSelect>
      </div>
      <PoliciesTable
        policies={data?.items}
        loading={isLoading}
        onEdit={(p) => setDialog({ open: true, policy: p })}
        empty={<EmptyState icon={ShieldCheck} title="No policies" description={canAdd ? "Record worker accident cover or site policies." : undefined} />}
      />
      <PolicyDialog open={dialog.open} policy={dialog.policy} onClose={() => setDialog({ open: false })} />
    </>
  );
}
