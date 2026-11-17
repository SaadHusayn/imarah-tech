"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useProjectOptions } from "@/features/projects/api";
import { useAddWageRate, useAssign } from "@/features/workers/api";
import { decimalString, handleFormError, nn, todayISO } from "@/lib/forms";
import { t } from "@/lib/i18n";
import { WAGE_TYPE, entries } from "@/lib/labels";

const assignSchema = z
  .object({
    project_id: z.string().min(1, "Pick a project"),
    start_date: z.string().min(1, "Required"),
    end_date: z.string(),
  })
  .refine((v) => !v.end_date || v.end_date >= v.start_date, { path: ["end_date"], message: "Must be on or after start" });
type AssignValues = z.infer<typeof assignSchema>;

export function AssignDialog({
  workerId,
  workerName,
  open,
  onClose,
  fixedProjectId,
}: {
  workerId: string;
  workerName: string;
  open: boolean;
  onClose: () => void;
  fixedProjectId?: string;
}) {
  const assign = useAssign(workerId);
  const projects = useProjectOptions();
  const form = useForm<AssignValues>({ resolver: zodResolver(assignSchema) });
  useEffect(() => {
    if (open) form.reset({ project_id: fixedProjectId ?? "", start_date: todayISO(), end_date: "" });
  }, [open, fixedProjectId, form]);

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      await assign.mutateAsync({ project_id: v.project_id, start_date: v.start_date, end_date: nn(v.end_date) });
      toast.success(`${workerName} assigned`);
      onClose();
    } catch (err) {
      handleFormError(form, err, {
        ASSIGNMENT_OVERLAP: "start_date",
        CONTRACT_REQUIRED: "project_id",
        INVALID_DATES: "start_date",
        WORKER_NOT_ACTIVE: "project_id",
      });
    }
  });
  const { errors } = form.formState;

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Assign to project</DialogTitle>
          <DialogDescription>{workerName} can be on one project at a time. End the current assignment first if needed.</DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2" noValidate>
          {!fixedProjectId ? (
            <FormField label="Project" htmlFor="as_project" error={errors.project_id?.message} className="sm:col-span-2">
              <NativeSelect id="as_project" {...form.register("project_id")}>
                <option value="">Select…</option>
                {projects.data?.items.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} · {p.name}
                  </option>
                ))}
              </NativeSelect>
            </FormField>
          ) : errors.project_id ? (
            <p className="text-destructive text-sm sm:col-span-2">{errors.project_id.message}</p>
          ) : null}
          <FormField label="From" htmlFor="as_start" error={errors.start_date?.message}>
            <Input id="as_start" type="date" {...form.register("start_date")} />
          </FormField>
          <FormField label="Until (optional)" htmlFor="as_end" error={errors.end_date?.message}>
            <Input id="as_end" type="date" {...form.register("end_date")} />
          </FormField>
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={onClose}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={assign.isPending}>
              {assign.isPending ? <Loader2 className="animate-spin" /> : null}
              Assign
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

const wageSchema = z.object({
  wage_type: z.enum(["daily", "monthly"]),
  rate: decimalString("Rate", { allowZero: false }),
  effective_from: z.string().min(1, "Required"),
  note: z.string().max(500),
});
type WageValues = z.infer<typeof wageSchema>;

export function WageDialog({ workerId, open, onClose }: { workerId: string; open: boolean; onClose: () => void }) {
  const add = useAddWageRate(workerId);
  const form = useForm<WageValues>({ resolver: zodResolver(wageSchema) });
  useEffect(() => {
    if (open) form.reset({ wage_type: "daily", rate: "", effective_from: todayISO(), note: "" });
  }, [open, form]);

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      await add.mutateAsync({ ...v, note: nn(v.note) });
      toast.success("Wage rate added");
      onClose();
    } catch (err) {
      handleFormError(form, err, { WAGE_RATE_EXISTS: "effective_from" });
    }
  });
  const { errors } = form.formState;

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Change wage</DialogTitle>
          <DialogDescription>
            The new rate applies from the chosen date. Earlier days keep the old rate, so past payroll stays correct.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2" noValidate>
          <FormField label="Wage type" htmlFor="wg_type">
            <NativeSelect id="wg_type" {...form.register("wage_type")}>
              {entries(WAGE_TYPE).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField label="Rate (PKR)" htmlFor="wg_rate" error={errors.rate?.message}>
            <Input id="wg_rate" inputMode="decimal" {...form.register("rate")} />
          </FormField>
          <FormField label="Effective from" htmlFor="wg_from" error={errors.effective_from?.message}>
            <Input id="wg_from" type="date" {...form.register("effective_from")} />
          </FormField>
          <FormField label="Note" htmlFor="wg_note">
            <Input id="wg_note" placeholder="e.g. annual raise" {...form.register("note")} />
          </FormField>
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={onClose}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={add.isPending}>
              {add.isPending ? <Loader2 className="animate-spin" /> : null}
              {t("common.save")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
