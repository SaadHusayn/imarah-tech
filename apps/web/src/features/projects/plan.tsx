"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  AlertTriangle,
  ListChecks,
  Loader2,
  MoreHorizontal,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { EmptyState } from "@/components/empty-state";
import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { PageSpinner } from "@/components/route-params";
import { StatusBadge } from "@/components/status-badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useContracts } from "@/features/contractors/api";
import {
  type Milestone,
  type Task,
  useArchiveMilestone,
  useArchiveTask,
  useMilestones,
  useSaveMilestone,
  useSaveTask,
  useTasks,
} from "@/features/projects/api";
import {
  ProgressBar,
  ProgressHeader,
  TaskHistorySheet,
  UpdateProgressDialog,
} from "@/features/progress/progress-ui";
import { errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate } from "@/lib/format";
import { handleFormError, nn } from "@/lib/forms";
import { t } from "@/lib/i18n";
import { MILESTONE_STATUS, TASK_STATUS, entries } from "@/lib/labels";

const dateOrder = (a: string, b: string) => !a || !b || b >= a;

const milestoneSchema = z
  .object({
    name: z.string().trim().min(1, "Required").max(200),
    description: z.string().max(2000),
    weight_pct: z
      .string()
      .trim()
      .refine((v) => Number(v) > 0 && Number(v) <= 100, "Between 0 and 100"),
    planned_start: z.string(),
    planned_end: z.string(),
    status: z.enum(["not_started", "in_progress", "done"]),
  })
  .refine((v) => dateOrder(v.planned_start, v.planned_end), {
    path: ["planned_end"],
    message: "Must be on or after start",
  });
type MilestoneValues = z.infer<typeof milestoneSchema>;

const taskSchema = z
  .object({
    milestone_id: z.string().min(1, "Pick a milestone"),
    contract_id: z.string(),
    name: z.string().trim().min(1, "Required").max(200),
    description: z.string().max(2000),
    weight: z
      .string()
      .trim()
      .refine((v) => Number(v) > 0, "Must be > 0"),
    planned_start: z.string(),
    planned_end: z.string(),
    status: z.enum(["not_started", "in_progress", "blocked", "done"]),
  })
  .refine((v) => dateOrder(v.planned_start, v.planned_end), {
    path: ["planned_end"],
    message: "Must be on or after start",
  });
type TaskValues = z.infer<typeof taskSchema>;

export function ProjectPlan({ projectId }: { projectId: string }) {
  const role = useAuth((s) => s.user?.role);
  const canEdit = role === "org_admin" || role === "site_manager";
  const milestones = useMilestones(projectId);
  const tasks = useTasks(projectId);
  const [msDialog, setMsDialog] = useState<{
    open: boolean;
    milestone?: Milestone;
  }>({ open: false });
  const [taskDialog, setTaskDialog] = useState<{
    open: boolean;
    task?: Task;
    milestoneId?: string;
  }>({ open: false });
  const [toDelete, setToDelete] = useState<{
    kind: "milestone" | "task";
    id: string;
    name: string;
  } | null>(null);
  const [updating, setUpdating] = useState<Task | null>(null);
  const [historyFor, setHistoryFor] = useState<Task | null>(null);
  const archiveMs = useArchiveMilestone(projectId);
  const archiveTask = useArchiveTask(projectId);

  if (milestones.isLoading || tasks.isLoading) return <PageSpinner />;
  const ms = milestones.data?.items ?? [];
  const byMilestone = new Map<string, Task[]>();
  for (const task of tasks.data ?? [])
    byMilestone.set(task.milestone_id, [
      ...(byMilestone.get(task.milestone_id) ?? []),
      task,
    ]);

  return (
    <div className="grid gap-4">
      {ms.length > 0 ? <ProgressHeader projectId={projectId} /> : null}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-muted-foreground text-sm">
          Milestones carry a weight (% of the project); tasks roll up into them.
          Tap a task&apos;s bar to update its progress.
        </p>
        {canEdit ? (
          <Button onClick={() => setMsDialog({ open: true })}>
            <Plus /> Milestone
          </Button>
        ) : null}
      </div>
      {milestones.data && ms.length > 0 && !milestones.data.weights_valid ? (
        <Alert>
          <AlertTriangle />
          <AlertDescription>
            Milestone weights total {Number(milestones.data.weights_total)}%.
            They should add up to 100% for project progress to be accurate.
          </AlertDescription>
        </Alert>
      ) : null}

      {ms.length === 0 ? (
        <EmptyState
          icon={ListChecks}
          title="No milestones yet"
          description={
            canEdit
              ? "Break the project into milestones (e.g. Foundation, Structure, Finishing)."
              : undefined
          }
          action={
            canEdit ? (
              <Button onClick={() => setMsDialog({ open: true })}>
                <Plus /> Add milestone
              </Button>
            ) : null
          }
        />
      ) : (
        ms.map((m) => (
          <Card key={m.id}>
            <CardHeader className="flex flex-row items-start justify-between gap-2">
              <div className="min-w-0">
                <CardTitle className="flex flex-wrap items-center gap-2">
                  {m.name}{" "}
                  <Badge variant="outline">{Number(m.weight_pct)}%</Badge>
                  <StatusBadge status={m.status} labels={MILESTONE_STATUS} />
                </CardTitle>
                <p className="text-muted-foreground mt-1 text-xs">
                  {m.planned_start || m.planned_end
                    ? `${formatDate(m.planned_start)} → ${formatDate(m.planned_end)}`
                    : "No planned dates"}
                </p>
              </div>
              {canEdit ? (
                <div className="flex shrink-0 gap-1">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      setTaskDialog({ open: true, milestoneId: m.id })
                    }
                  >
                    <Plus /> Task
                  </Button>
                  <RowMenu
                    onEdit={() => setMsDialog({ open: true, milestone: m })}
                    onDelete={() =>
                      setToDelete({ kind: "milestone", id: m.id, name: m.name })
                    }
                  />
                </div>
              ) : null}
            </CardHeader>
            <CardContent>
              {(byMilestone.get(m.id) ?? []).length === 0 ? (
                <p className="text-muted-foreground text-sm">No tasks.</p>
              ) : (
                <ul className="divide-y">
                  {(byMilestone.get(m.id) ?? []).map((task) => (
                    <li key={task.id} className="flex items-center gap-3 py-2">
                      <div className="min-w-0 flex-1">
                        <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
                          <button
                            type="button"
                            className="text-left hover:underline"
                            onClick={() => setHistoryFor(task)}
                          >
                            {task.name}
                          </button>
                          {task.is_overdue ? (
                            <Badge variant="destructive">Overdue</Badge>
                          ) : null}
                        </p>
                        <p className="text-muted-foreground text-xs">
                          {task.planned_start || task.planned_end
                            ? `${formatDate(task.planned_start)} → ${formatDate(task.planned_end)}`
                            : "No planned dates"}
                          {" · weight "}
                          {Number(task.weight)}
                        </p>
                      </div>
                      <button
                        type="button"
                        disabled={!canEdit}
                        onClick={() => setUpdating(task)}
                        className="w-20 text-left disabled:cursor-default sm:w-28"
                        aria-label={`Update progress of ${task.name}`}
                      >
                        <ProgressBar
                          pct={Number(task.progress_pct)}
                          className="h-1.5"
                        />
                        <p className="text-muted-foreground mt-0.5 text-right text-xs tabular-nums">
                          {Number(task.progress_pct)}%{canEdit ? " ✎" : ""}
                        </p>
                      </button>
                      <StatusBadge status={task.status} labels={TASK_STATUS} />
                      {canEdit ? (
                        <RowMenu
                          onEdit={() => setTaskDialog({ open: true, task })}
                          onDelete={() =>
                            setToDelete({
                              kind: "task",
                              id: task.id,
                              name: task.name,
                            })
                          }
                        />
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        ))
      )}

      <UpdateProgressDialog
        projectId={projectId}
        task={updating}
        onClose={() => setUpdating(null)}
      />
      <TaskHistorySheet task={historyFor} onClose={() => setHistoryFor(null)} />
      <MilestoneDialog
        projectId={projectId}
        {...msDialog}
        onClose={() => setMsDialog({ open: false })}
      />
      <TaskDialog
        projectId={projectId}
        milestones={ms}
        {...taskDialog}
        onClose={() => setTaskDialog({ open: false })}
      />
      <ConfirmDialog
        open={!!toDelete}
        onOpenChange={(o) => !o && setToDelete(null)}
        title={`Remove ${toDelete?.kind}?`}
        description={
          toDelete?.kind === "milestone"
            ? `"${toDelete.name}" and all its tasks will be archived.`
            : `"${toDelete?.name}" will be archived.`
        }
        confirmLabel="Remove"
        destructive
        pending={archiveMs.isPending || archiveTask.isPending}
        onConfirm={async () => {
          if (!toDelete) return;
          try {
            if (toDelete.kind === "milestone")
              await archiveMs.mutateAsync(toDelete.id);
            else await archiveTask.mutateAsync(toDelete.id);
            toast.success("Removed");
            setToDelete(null);
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }}
      />
    </div>
  );
}

function RowMenu({
  onEdit,
  onDelete,
}: {
  onEdit: () => void;
  onDelete: () => void;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={<Button variant="ghost" size="icon" aria-label="Actions" />}
      >
        <MoreHorizontal />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-40">
        <DropdownMenuItem onClick={onEdit}>
          <Pencil /> {t("common.edit")}
        </DropdownMenuItem>
        <DropdownMenuItem variant="destructive" onClick={onDelete}>
          <Trash2 /> Remove
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function MilestoneDialog({
  projectId,
  open,
  milestone,
  onClose,
}: {
  projectId: string;
  open: boolean;
  milestone?: Milestone;
  onClose: () => void;
}) {
  const save = useSaveMilestone(projectId);
  const form = useForm<MilestoneValues>({
    resolver: zodResolver(milestoneSchema),
  });
  useEffect(() => {
    if (open)
      form.reset({
        name: milestone?.name ?? "",
        description: milestone?.description ?? "",
        weight_pct: milestone ? String(Number(milestone.weight_pct)) : "",
        planned_start: milestone?.planned_start ?? "",
        planned_end: milestone?.planned_end ?? "",
        status: milestone?.status ?? "not_started",
      });
  }, [open, milestone, form]);

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      await save.mutateAsync({
        id: milestone?.id,
        body: {
          name: v.name,
          description: nn(v.description),
          weight_pct: v.weight_pct,
          planned_start: nn(v.planned_start),
          planned_end: nn(v.planned_end),
          status: v.status,
        },
      });
      toast.success(milestone ? "Milestone updated" : "Milestone added");
      onClose();
    } catch (err) {
      handleFormError(form, err, { MILESTONE_WEIGHTS_INVALID: "weight_pct" });
    }
  });
  const { errors } = form.formState;

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            {milestone ? "Edit milestone" : "New milestone"}
          </DialogTitle>
        </DialogHeader>
        <form
          onSubmit={onSubmit}
          className="grid gap-4 sm:grid-cols-2"
          noValidate
        >
          <FormField
            label="Name"
            htmlFor="ms_name"
            error={errors.name?.message}
            className="sm:col-span-2"
          >
            <Input
              id="ms_name"
              placeholder="e.g. Foundation"
              {...form.register("name")}
            />
          </FormField>
          <FormField
            label="Weight (% of project)"
            htmlFor="ms_weight"
            error={errors.weight_pct?.message}
          >
            <Input
              id="ms_weight"
              inputMode="decimal"
              {...form.register("weight_pct")}
            />
          </FormField>
          <FormField label="Status" htmlFor="ms_status">
            <NativeSelect id="ms_status" {...form.register("status")}>
              {entries(MILESTONE_STATUS).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField label="Planned start" htmlFor="ms_ps">
            <Input id="ms_ps" type="date" {...form.register("planned_start")} />
          </FormField>
          <FormField
            label="Planned end"
            htmlFor="ms_pe"
            error={errors.planned_end?.message}
          >
            <Input id="ms_pe" type="date" {...form.register("planned_end")} />
          </FormField>
          <FormField
            label="Description"
            htmlFor="ms_desc"
            className="sm:col-span-2"
          >
            <Textarea id="ms_desc" rows={2} {...form.register("description")} />
          </FormField>
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={onClose}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={save.isPending}>
              {save.isPending ? <Loader2 className="animate-spin" /> : null}
              {t("common.save")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function TaskDialog({
  projectId,
  milestones,
  open,
  task,
  milestoneId,
  onClose,
}: {
  projectId: string;
  milestones: Milestone[];
  open: boolean;
  task?: Task;
  milestoneId?: string;
  onClose: () => void;
}) {
  const save = useSaveTask(projectId);
  const contracts = useContracts({ project_id: projectId }, open);
  const form = useForm<TaskValues>({ resolver: zodResolver(taskSchema) });
  useEffect(() => {
    if (open)
      form.reset({
        milestone_id:
          task?.milestone_id ?? milestoneId ?? milestones[0]?.id ?? "",
        contract_id: task?.contract_id ?? "",
        name: task?.name ?? "",
        description: task?.description ?? "",
        weight: task ? String(Number(task.weight)) : "1",
        planned_start: task?.planned_start ?? "",
        planned_end: task?.planned_end ?? "",
        status: task?.status ?? "not_started",
      });
  }, [open, task, milestoneId, milestones, form]);

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      await save.mutateAsync({
        id: task?.id,
        body: {
          milestone_id: v.milestone_id,
          contract_id: nn(v.contract_id),
          name: v.name,
          description: nn(v.description),
          weight: v.weight,
          planned_start: nn(v.planned_start),
          planned_end: nn(v.planned_end),
          status: v.status,
        },
      });
      toast.success(task ? "Task updated" : "Task added");
      onClose();
    } catch (err) {
      handleFormError(form, err, {
        CONTRACT_PROJECT_MISMATCH: "contract_id",
        CONTRACT_CANCELLED: "contract_id",
      });
    }
  });
  const { errors } = form.formState;
  const usable =
    contracts.data?.items.filter((c) => c.status !== "cancelled") ?? [];

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{task ? "Edit task" : "New task"}</DialogTitle>
        </DialogHeader>
        <form
          onSubmit={onSubmit}
          className="grid gap-4 sm:grid-cols-2"
          noValidate
        >
          <FormField
            label="Name"
            htmlFor="t_name"
            error={errors.name?.message}
            className="sm:col-span-2"
          >
            <Input
              id="t_name"
              placeholder="e.g. Brickwork ground floor"
              {...form.register("name")}
            />
          </FormField>
          <FormField
            label="Milestone"
            htmlFor="t_ms"
            error={errors.milestone_id?.message}
          >
            <NativeSelect id="t_ms" {...form.register("milestone_id")}>
              {milestones.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField
            label="Contract (optional)"
            htmlFor="t_contract"
            error={errors.contract_id?.message}
            hint="Who is doing this work"
          >
            <NativeSelect id="t_contract" {...form.register("contract_id")}>
              <option value="">— In-house —</option>
              {usable.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.contractor_name}: {c.title}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField label="Planned start" htmlFor="t_ps">
            <Input id="t_ps" type="date" {...form.register("planned_start")} />
          </FormField>
          <FormField
            label="Planned end"
            htmlFor="t_pe"
            error={errors.planned_end?.message}
          >
            <Input id="t_pe" type="date" {...form.register("planned_end")} />
          </FormField>
          <FormField
            label="Weight"
            htmlFor="t_weight"
            error={errors.weight?.message}
            hint="Relative size within the milestone"
          >
            <Input
              id="t_weight"
              inputMode="decimal"
              {...form.register("weight")}
            />
          </FormField>
          <FormField label="Status" htmlFor="t_status">
            <NativeSelect id="t_status" {...form.register("status")}>
              {entries(TASK_STATUS).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField
            label="Description"
            htmlFor="t_desc"
            className="sm:col-span-2"
          >
            <Textarea id="t_desc" rows={2} {...form.register("description")} />
          </FormField>
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={onClose}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={save.isPending}>
              {save.isPending ? <Loader2 className="animate-spin" /> : null}
              {t("common.save")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
