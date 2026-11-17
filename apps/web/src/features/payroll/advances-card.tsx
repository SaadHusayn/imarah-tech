"use client";

import { Loader2, Plus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useAdvances, useCreateAdvance } from "@/features/payroll/api";
import { useProjectOptions } from "@/features/projects/api";
import type { Worker } from "@/features/workers/api";
import { errorMessage } from "@/lib/api/client";
import { formatDate, formatMoney } from "@/lib/format";
import { todayISO } from "@/lib/forms";
import { t } from "@/lib/i18n";

/** Shown only to whoever runs this worker's payroll (contractor for own crew; admin/SM for direct hires). */
export function AdvancesCard({ worker }: { worker: Worker }) {
  const advances = useAdvances(worker.id);
  const [open, setOpen] = useState(false);
  const outstanding = advances.data?.reduce((s, a) => s + Number(a.remaining), 0) ?? 0;

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between">
        <div>
          <CardTitle>Advances</CardTitle>
          <CardDescription>Recovered automatically from the next payroll runs.</CardDescription>
        </div>
        <Button size="sm" variant="outline" onClick={() => setOpen(true)}>
          <Plus /> Advance
        </Button>
      </CardHeader>
      <CardContent>
        <p className="mb-2 text-sm">
          Outstanding: <strong className="tabular-nums">{formatMoney(outstanding)}</strong>
        </p>
        <ul className="divide-y text-sm">
          {advances.data?.map((a) => (
            <li key={a.id} className="flex items-center justify-between gap-2 py-2">
              <span>
                <span className="tabular-nums">{formatMoney(a.amount)}</span>
                <span className="text-muted-foreground"> · {formatDate(a.given_on)}{a.note ? ` · ${a.note}` : ""}</span>
              </span>
              <span className="text-muted-foreground text-xs tabular-nums">
                {Number(a.remaining) === 0 ? "recovered" : `${formatMoney(a.remaining)} left`}
              </span>
            </li>
          ))}
          {advances.data?.length === 0 ? <li className="text-muted-foreground py-2">No advances.</li> : null}
        </ul>
      </CardContent>
      <AdvanceDialog worker={worker} open={open} onClose={() => setOpen(false)} />
    </Card>
  );
}

function AdvanceDialog({ worker, open, onClose }: { worker: Worker; open: boolean; onClose: () => void }) {
  const create = useCreateAdvance(worker.id);
  const projects = useProjectOptions();
  const [projectId, setProjectId] = useState(worker.current_assignment?.project_id ?? "");
  const [givenOn, setGivenOn] = useState(todayISO());
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const valid = projectId && givenOn && /^\d+(\.\d{1,2})?$/.test(amount) && Number(amount) > 0;

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Record advance (peshgi)</DialogTitle>
          <DialogDescription>Cash given to {worker.full_name}. It is deducted from net pay in the next payroll runs on that project.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Project" htmlFor="adv_project" className="sm:col-span-2">
            <NativeSelect id="adv_project" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
              <option value="">Select…</option>
              {projects.data?.items.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.code} · {p.name}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField label="Given on" htmlFor="adv_date">
            <Input id="adv_date" type="date" max={todayISO()} value={givenOn} onChange={(e) => setGivenOn(e.target.value)} />
          </FormField>
          <FormField label="Amount (PKR)" htmlFor="adv_amount">
            <Input id="adv_amount" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} />
          </FormField>
          <FormField label="Note" htmlFor="adv_note" className="sm:col-span-2">
            <Input id="adv_note" value={note} onChange={(e) => setNote(e.target.value)} />
          </FormField>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button
            disabled={!valid || create.isPending}
            onClick={async () => {
              try {
                await create.mutateAsync({ project_id: projectId, given_on: givenOn, amount, note: note.trim() || null });
                toast.success("Advance recorded");
                setAmount("");
                setNote("");
                onClose();
              } catch (err) {
                toast.error(errorMessage(err));
              }
            }}
          >
            {create.isPending ? <Loader2 className="animate-spin" /> : null}
            {t("common.save")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
