"use client";

import { Handshake, Plus, Search } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { type Column, DataTable } from "@/components/data-table";
import { EmptyState } from "@/components/empty-state";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type Contractor, useContractors } from "@/features/contractors/api";
import { ContractorFormDialog } from "@/features/contractors/contractor-form-dialog";
import { useAuth } from "@/lib/auth/store";

export default function ContractorsPage() {
  const router = useRouter();
  const role = useAuth((s) => s.user?.role);
  const contractorId = useAuth((s) => s.user?.contractor_id);
  const canManage = role === "org_admin" || role === "site_manager";
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<"" | "active" | "inactive">("");
  const [creating, setCreating] = useState(false);

  // Contractors only have their own record: go straight to it. Viewers have no access.
  useEffect(() => {
    if (role === "contractor" && contractorId) router.replace(`/contractors/${contractorId}`);
    if (role === "viewer") router.replace("/dashboard");
  }, [role, contractorId, router]);
  useEffect(() => {
    const id = setTimeout(() => {
      setSearch(q);
      setPage(1);
    }, 300);
    return () => clearTimeout(id);
  }, [q]);

  const { data, isLoading } = useContractors({ page, q: search, status: status || undefined }, canManage);

  const columns: Column<Contractor>[] = [
    {
      key: "name",
      header: "Contractor",
      cell: (c) => (
        <Link href={`/contractors/${c.id}`} className="block min-w-0 hover:underline">
          <p className="truncate font-medium">{c.company_name ?? c.name}</p>
          <p className="text-muted-foreground truncate text-xs">
            {c.company_name ? c.name : "Individual"}
            {c.trade_specialty ? ` · ${c.trade_specialty}` : ""}
          </p>
        </Link>
      ),
    },
    { key: "phone", header: "Phone", hideOnMobile: true, cell: (c) => c.phone ?? "—" },
    { key: "workers", header: "Workers", className: "tabular-nums", cell: (c) => c.worker_count },
    {
      key: "login",
      header: "Login",
      hideOnMobile: true,
      cell: (c) => (c.login_email ? <Badge variant="secondary">Has login</Badge> : <span className="text-muted-foreground text-sm">—</span>),
    },
    { key: "status", header: "Status", cell: (c) => <StatusBadge status={c.status} labels={{ active: "Active", inactive: "Inactive" }} /> },
  ];

  if (!canManage) return null;

  return (
    <>
      <PageHeader
        title="Contractors"
        description="Thekedars and firms, their contracts and payments."
        actions={
          <Button onClick={() => setCreating(true)}>
            <Plus /> New contractor
          </Button>
        }
      />
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="text-muted-foreground pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2" />
          <Input placeholder="Name, company, CNIC, phone" className="pl-8" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <NativeSelect className="sm:w-40" value={status} onChange={(e) => setStatus(e.target.value as typeof status)} aria-label="Status">
          <option value="">All</option>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
        </NativeSelect>
      </div>
      <DataTable
        columns={columns}
        rows={data?.items}
        rowKey={(c) => c.id}
        loading={isLoading}
        page={page}
        total={data?.total ?? 0}
        onPageChange={setPage}
        empty={<EmptyState icon={Handshake} title="No contractors yet" description="Add the thekedars and firms you work with." />}
      />
      <ContractorFormDialog open={creating} onClose={() => setCreating(false)} onSaved={(c) => router.push(`/contractors/${c.id}`)} />
    </>
  );
}
