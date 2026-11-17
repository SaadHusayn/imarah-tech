"use client";

import { HardHat, Search, UserPlus } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { EmptyState } from "@/components/empty-state";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { type Worker, type WorkerLimited, useWorkers } from "@/features/workers/api";
import { WorkerAvatar } from "@/features/workers/worker-avatar";
import { AssignDialog } from "@/features/workers/worker-dialogs";
import { WorkersTable } from "@/features/workers/workers-table";
import { useAuth } from "@/lib/auth/store";
import { TRADE } from "@/lib/labels";

export function ProjectWorkers({ projectId }: { projectId: string }) {
  const role = useAuth((s) => s.user?.role);
  const canAssign = role !== "viewer";
  const [page, setPage] = useState(1);
  const [picking, setPicking] = useState(false);
  const [chosen, setChosen] = useState<Worker | WorkerLimited | null>(null);
  const { data, isLoading } = useWorkers({ page, project_id: projectId });

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-muted-foreground text-sm">
          {data ? `${data.total} worker${data.total === 1 ? "" : "s"} assigned today` : " "}
        </p>
        <div className="flex gap-2">
          {role !== "viewer" ? (
            <Button variant="outline" nativeButton={false} render={<Link href="/workers/new" />}>
              New worker
            </Button>
          ) : null}
          {canAssign ? (
            <Button onClick={() => setPicking(true)}>
              <UserPlus /> Assign worker
            </Button>
          ) : null}
        </div>
      </div>
      <WorkersTable
        rows={data?.items}
        loading={isLoading}
        page={page}
        total={data?.total ?? 0}
        onPageChange={setPage}
        showProject={false}
        empty={<EmptyState icon={HardHat} title="Nobody assigned yet" description={canAssign ? "Assign workers from your pool." : undefined} />}
      />
      <PickWorkerDialog
        open={picking}
        onClose={() => setPicking(false)}
        onPick={(w) => {
          setPicking(false);
          setChosen(w);
        }}
      />
      {chosen ? (
        <AssignDialog
          workerId={chosen.id}
          workerName={chosen.full_name}
          fixedProjectId={projectId}
          open={!!chosen}
          onClose={() => setChosen(null)}
        />
      ) : null}
    </div>
  );
}

function PickWorkerDialog({
  open,
  onClose,
  onPick,
}: {
  open: boolean;
  onClose: () => void;
  onPick: (w: Worker | WorkerLimited) => void;
}) {
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  useEffect(() => {
    const id = setTimeout(() => setSearch(q), 250);
    return () => clearTimeout(id);
  }, [q]);
  const { data, isLoading } = useWorkers({ page: 1, q: search, status: "active" });
  const free = data?.items.filter((w) => !w.current_assignment) ?? [];

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Assign a worker</DialogTitle>
          <DialogDescription>Active workers who are not on any project today.</DialogDescription>
        </DialogHeader>
        <div className="relative">
          <Search className="text-muted-foreground pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2" />
          <Input autoFocus placeholder="Search name or CNIC" className="pl-8" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <ul className="max-h-80 divide-y overflow-y-auto rounded-lg border">
          {isLoading ? (
            <li className="text-muted-foreground p-4 text-center text-sm">Loading…</li>
          ) : free.length === 0 ? (
            <li className="text-muted-foreground p-4 text-center text-sm">No unassigned workers match.</li>
          ) : (
            free.map((w) => (
              <li key={w.id}>
                <button type="button" onClick={() => onPick(w)} className="hover:bg-muted flex w-full items-center gap-3 px-3 py-2 text-left">
                  <WorkerAvatar name={w.full_name} src={w.photo_thumb_url} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium">{w.full_name}</span>
                    <span className="text-muted-foreground block truncate text-xs">
                      {TRADE[w.trade]} · {w.contractor_name ?? "Direct hire"}
                    </span>
                  </span>
                </button>
              </li>
            ))
          )}
        </ul>
      </DialogContent>
    </Dialog>
  );
}
