"use client";

import { HardHat, Plus, Search } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { EmptyState } from "@/components/empty-state";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useContractors } from "@/features/contractors/api";
import { useProjectOptions } from "@/features/projects/api";
import { type Trade, type WorkerStatus, useWorkers } from "@/features/workers/api";
import { WorkersTable } from "@/features/workers/workers-table";
import { useAuth } from "@/lib/auth/store";
import { TRADE, WORKER_STATUS, entries } from "@/lib/labels";

export default function WorkersPage() {
  const role = useAuth((s) => s.user?.role);
  const canAdd = role !== "viewer";
  const managesOrg = role === "org_admin" || role === "site_manager";
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [projectId, setProjectId] = useState("");
  const [employer, setEmployer] = useState(""); // "" all | "direct" | contractor id
  const [trade, setTrade] = useState<Trade | "">("");
  const [status, setStatus] = useState<WorkerStatus | "">("active");

  useEffect(() => {
    const id = setTimeout(() => {
      setSearch(q);
      setPage(1);
    }, 300);
    return () => clearTimeout(id);
  }, [q]);

  const projects = useProjectOptions();
  const contractors = useContractors({ pageSize: 100 }, managesOrg);
  const { data, isLoading } = useWorkers({
    page,
    q: search,
    project_id: projectId || undefined,
    contractor_id: employer && employer !== "direct" ? employer : undefined,
    direct_only: employer === "direct",
    trade: trade || undefined,
    status: status || undefined,
  });
  const reset = (fn: () => void) => {
    fn();
    setPage(1);
  };

  return (
    <>
      <PageHeader
        title="Workers"
        description={role === "contractor" ? "Your crew." : "Everyone working for your organization and its contractors."}
        actions={
          canAdd ? (
            <Button nativeButton={false} render={<Link href="/workers/new" />}>
              <Plus /> Add worker
            </Button>
          ) : null
        }
      />
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative sm:col-span-2 lg:col-span-1">
          <Search className="text-muted-foreground pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2" />
          <Input placeholder="Name, CNIC, phone" className="pl-8" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <NativeSelect value={projectId} onChange={(e) => reset(() => setProjectId(e.target.value))} aria-label="Project">
          <option value="">All projects</option>
          {projects.data?.items.map((p) => (
            <option key={p.id} value={p.id}>
              {p.code} · {p.name}
            </option>
          ))}
        </NativeSelect>
        {managesOrg ? (
          <NativeSelect value={employer} onChange={(e) => reset(() => setEmployer(e.target.value))} aria-label="Employer">
            <option value="">All employers</option>
            <option value="direct">Direct hires</option>
            {contractors.data?.items.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </NativeSelect>
        ) : null}
        <NativeSelect value={trade} onChange={(e) => reset(() => setTrade(e.target.value as Trade | ""))} aria-label="Trade">
          <option value="">All trades</option>
          {entries(TRADE).map(([k, l]) => (
            <option key={k} value={k}>
              {l}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect value={status} onChange={(e) => reset(() => setStatus(e.target.value as WorkerStatus | ""))} aria-label="Status">
          <option value="">Any status</option>
          {entries(WORKER_STATUS).map(([k, l]) => (
            <option key={k} value={k}>
              {l}
            </option>
          ))}
        </NativeSelect>
      </div>
      <WorkersTable
        rows={data?.items}
        loading={isLoading}
        page={page}
        total={data?.total ?? 0}
        onPageChange={setPage}
        empty={
          <EmptyState
            icon={HardHat}
            title="No workers found"
            description={canAdd ? "Add workers, then assign them to a project." : undefined}
          />
        }
      />
    </>
  );
}
