"use client";

import { Plus, ShieldAlert, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { type Policy, usePolicies, useUninsured } from "@/features/insurance/api";
import { PoliciesTable, PolicyDialog } from "@/features/insurance/policies-ui";
import { useAuth } from "@/lib/auth/store";
import { TRADE } from "@/lib/labels";

export function ProjectInsurance({ projectId }: { projectId: string }) {
  const role = useAuth((s) => s.user?.role);
  const manager = role === "org_admin" || role === "site_manager";
  const policies = usePolicies({ scope: "project", project_id: projectId });
  const uninsured = useUninsured(projectId, manager);
  const [dialog, setDialog] = useState<{ open: boolean; policy?: Policy }>({ open: false });

  return (
    <div className="grid gap-5">
      {manager ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              {uninsured.data?.length ? <ShieldAlert className="size-5 text-red-600" /> : <ShieldCheck className="size-5 text-emerald-600" />}
              {uninsured.data?.length ? `${uninsured.data.length} uninsured on site today` : "Everyone on site is covered"}
            </CardTitle>
            <CardDescription>Workers assigned today with no policy in force — neither their own nor a group policy listing them.</CardDescription>
          </CardHeader>
          {uninsured.data?.length ? (
            <CardContent>
              <ul className="divide-y text-sm">
                {uninsured.data.map((w) => (
                  <li key={w.worker_id} className="flex justify-between py-2">
                    <Link href={`/workers/${w.worker_id}`} className="hover:underline">
                      {w.full_name}
                    </Link>
                    <span className="text-muted-foreground text-xs">
                      {TRADE[w.trade]} · {w.contractor_name ?? "Direct hire"}
                    </span>
                  </li>
                ))}
              </ul>
            </CardContent>
          ) : null}
        </Card>
      ) : null}

      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Site &amp; group policies</h2>
        {manager ? (
          <Button onClick={() => setDialog({ open: true })}>
            <Plus /> New policy
          </Button>
        ) : null}
      </div>
      <PoliciesTable
        policies={policies.data?.items}
        loading={policies.isLoading}
        showTarget={false}
        onEdit={(p) => setDialog({ open: true, policy: p })}
        empty="No project policies (e.g. contractor's all risk, group life)."
      />
      <PolicyDialog
        open={dialog.open}
        policy={dialog.policy}
        fixed={{ scope: "project", project_id: projectId }}
        onClose={() => setDialog({ open: false })}
      />
    </div>
  );
}

export function WorkerInsuranceCard({ workerId, canAdd }: { workerId: string; canAdd: boolean }) {
  const policies = usePolicies({ worker_id: workerId });
  const [dialog, setDialog] = useState<{ open: boolean; policy?: Policy }>({ open: false });
  const inForce = policies.data?.items.some((p) => p.status === "active" || p.status === "expiring_soon");
  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between">
        <div>
          <CardTitle className="flex items-center gap-2">
            Insurance
            {policies.data ? (
              inForce ? <ShieldCheck className="size-4 text-emerald-600" /> : <ShieldAlert className="size-4 text-red-600" />
            ) : null}
          </CardTitle>
          <CardDescription>Own policies and group policies that list this worker.</CardDescription>
        </div>
        {canAdd ? (
          <Button size="sm" variant="outline" onClick={() => setDialog({ open: true })}>
            <Plus /> Policy
          </Button>
        ) : null}
      </CardHeader>
      <CardContent>
        <PoliciesTable
          policies={policies.data?.items}
          loading={policies.isLoading}
          showTarget={false}
          onEdit={(p) => setDialog({ open: true, policy: p })}
          empty="Not insured."
        />
      </CardContent>
      <PolicyDialog open={dialog.open} policy={dialog.policy} fixed={{ scope: "worker", worker_id: workerId }} onClose={() => setDialog({ open: false })} />
    </Card>
  );
}
