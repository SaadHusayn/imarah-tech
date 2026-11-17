"use client";

import { Building, CalendarRange, MapPin, Plus, Search } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { EmptyState } from "@/components/empty-state";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { type ProjectStatus, useProjects } from "@/features/projects/api";
import { ProjectFormDialog } from "@/features/projects/project-form-dialog";
import { useAuth } from "@/lib/auth/store";
import { formatDate, formatMoney } from "@/lib/format";
import { PROJECT_STATUS, entries } from "@/lib/labels";

export default function ProjectsPage() {
  const router = useRouter();
  const isAdmin = useAuth((s) => s.user?.role === "org_admin");
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<ProjectStatus | "">("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    const id = setTimeout(() => setSearch(q), 300);
    return () => clearTimeout(id);
  }, [q]);

  const { data, isLoading } = useProjects({ q: search, status: status || undefined, pageSize: 100 });

  return (
    <>
      <PageHeader
        title="Projects"
        description="Construction sites you can access."
        actions={
          isAdmin ? (
            <Button onClick={() => setCreating(true)}>
              <Plus /> New project
            </Button>
          ) : null
        }
      />
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="text-muted-foreground pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2" />
          <Input placeholder="Search name, code or client" className="pl-8" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <NativeSelect className="sm:w-44" value={status} onChange={(e) => setStatus(e.target.value as ProjectStatus | "")} aria-label="Status">
          <option value="">All statuses</option>
          {entries(PROJECT_STATUS).map(([k, l]) => (
            <option key={k} value={k}>
              {l}
            </option>
          ))}
        </NativeSelect>
      </div>

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-36 rounded-xl" />
          ))}
        </div>
      ) : data && data.items.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((p) => (
            <Link key={p.id} href={`/projects/${p.id}`} className="group">
              <Card className="group-hover:ring-ring/40 h-full transition-shadow">
                <CardHeader>
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-muted-foreground font-mono text-xs">{p.code}</p>
                      <CardTitle className="truncate">{p.name}</CardTitle>
                    </div>
                    <StatusBadge status={p.status} labels={PROJECT_STATUS} />
                  </div>
                </CardHeader>
                <CardContent className="text-muted-foreground grid gap-1.5 text-sm">
                  {p.client_name ? (
                    <p className="flex items-center gap-2">
                      <Building className="size-4 shrink-0" /> <span className="truncate">{p.client_name}</span>
                    </p>
                  ) : null}
                  {p.address ? (
                    <p className="flex items-center gap-2">
                      <MapPin className="size-4 shrink-0" /> <span className="truncate">{p.address}</span>
                    </p>
                  ) : null}
                  <p className="flex items-center gap-2">
                    <CalendarRange className="size-4 shrink-0" /> {formatDate(p.start_date)} → {formatDate(p.expected_end_date)}
                  </p>
                  <p className="text-foreground font-medium">{formatMoney(p.budget)}</p>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={Building}
          title={search || status ? "No projects match" : "No projects yet"}
          description={
            isAdmin ? "Create your first project to start adding workers and contractors." : "Ask your admin to add you to a project."
          }
          action={
            isAdmin && !search && !status ? (
              <Button onClick={() => setCreating(true)}>
                <Plus /> New project
              </Button>
            ) : null
          }
        />
      )}

      <ProjectFormDialog open={creating} onOpenChange={setCreating} onSaved={(p) => router.push(`/projects/${p.id}`)} />
    </>
  );
}
