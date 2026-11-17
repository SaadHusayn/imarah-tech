"use client";

import { Camera, Loader2, TrendingDown, TrendingUp } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { FormField } from "@/components/form-field";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import { openFile } from "@/features/insurance/api";
import {
  useAddProgress,
  useProgress,
  useTaskHistory,
} from "@/features/progress/api";
import { errorMessage } from "@/lib/api/client";
import { formatDate, formatDateTime } from "@/lib/format";
import { todayISO } from "@/lib/forms";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export function ProgressBar({
  pct,
  className,
}: {
  pct: number;
  className?: string;
}) {
  return (
    <div className={cn("bg-muted h-2 overflow-hidden rounded-full", className)}>
      <div
        className="bg-primary h-full transition-all"
        style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
      />
    </div>
  );
}

/** Project % vs time elapsed, with on-track badge (PRG-02, PRG-06). */
export function ProgressHeader({ projectId }: { projectId: string }) {
  const { data } = useProgress(projectId);
  if (!data) return null;
  const done = Number(data.progress_pct);
  const time = Number(data.time_elapsed_pct);
  return (
    <div className="grid gap-3 rounded-xl border p-4 sm:grid-cols-[1fr_auto] sm:items-center">
      <div className="grid gap-2">
        <div className="flex flex-wrap items-baseline gap-x-3">
          <span className="text-3xl font-semibold tabular-nums">{done}%</span>
          <span className="text-muted-foreground text-sm">
            complete · {time}% of planned time used
          </span>
        </div>
        <div className="relative">
          <ProgressBar pct={done} className="h-3" />
          <div
            className="bg-foreground absolute top-0 h-3 w-0.5"
            style={{ left: `${Math.min(100, time)}%` }}
            title="Time elapsed"
          />
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        {data.on_track ? (
          <Badge className="bg-emerald-600 text-white">
            <TrendingUp /> On track
          </Badge>
        ) : (
          <Badge variant="destructive">
            <TrendingDown /> Behind schedule
          </Badge>
        )}
        {data.overdue_tasks ? (
          <Badge variant="destructive">{data.overdue_tasks} overdue</Badge>
        ) : null}
      </div>
    </div>
  );
}

export function UpdateProgressDialog({
  projectId,
  task,
  onClose,
}: {
  projectId: string;
  task: { id: string; name: string; progress_pct: string } | null;
  onClose: () => void;
}) {
  return (
    <Dialog open={!!task} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Update progress</DialogTitle>
          <DialogDescription>{task?.name}</DialogDescription>
        </DialogHeader>
        {task ? (
          <UpdateForm
            key={task.id}
            projectId={projectId}
            task={task}
            onDone={onClose}
          />
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

function UpdateForm({
  projectId,
  task,
  onDone,
}: {
  projectId: string;
  task: { id: string; progress_pct: string };
  onDone: () => void;
}) {
  const add = useAddProgress(projectId);
  const [pct, setPct] = useState(String(Number(task.progress_pct)));
  const [day, setDay] = useState(todayISO());
  const [note, setNote] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const n = Number(pct);
  const valid = pct !== "" && Number.isFinite(n) && n >= 0 && n <= 100 && day;

  return (
    <div className="grid gap-4">
      <div className="grid gap-2">
        <div className="flex items-center justify-between text-sm">
          <span>% complete</span>
          <span className="font-semibold tabular-nums">
            {Number.isFinite(n) ? n : "—"}%
          </span>
        </div>
        <input
          type="range"
          min={0}
          max={100}
          step={5}
          value={Number.isFinite(n) ? n : 0}
          onChange={(e) => setPct(e.target.value)}
          className="accent-primary w-full"
          aria-label="Percent complete"
        />
        <div className="flex gap-1">
          {[25, 50, 75, 100].map((v) => (
            <Button
              key={v}
              type="button"
              size="sm"
              variant="outline"
              onClick={() => setPct(String(v))}
            >
              {v}%
            </Button>
          ))}
          <Input
            className="ml-auto w-20"
            inputMode="decimal"
            value={pct}
            onChange={(e) => setPct(e.target.value)}
            aria-label="Exact percent"
          />
        </div>
      </div>
      <FormField
        label="Work done on"
        htmlFor="pu_day"
        hint="Missed a day? Pick the date the work happened."
      >
        <Input
          id="pu_day"
          type="date"
          max={todayISO()}
          value={day}
          onChange={(e) => setDay(e.target.value)}
        />
      </FormField>
      <FormField label="Note" htmlFor="pu_note">
        <Textarea
          id="pu_note"
          rows={2}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
      </FormField>
      <FormField label="Photo (optional)" htmlFor="pu_photo">
        <Input
          id="pu_photo"
          ref={fileRef}
          type="file"
          accept="image/*"
          capture="environment"
        />
      </FormField>
      <DialogFooter>
        <Button variant="outline" onClick={onDone}>
          {t("common.cancel")}
        </Button>
        <Button
          disabled={!valid || add.isPending}
          onClick={async () => {
            try {
              const res = await add.mutateAsync({
                taskId: task.id,
                body: {
                  new_pct: pct,
                  effective_date: day,
                  note: note.trim() || null,
                },
                photo: fileRef.current?.files?.[0] ?? null,
              });
              if (res.warning) toast.warning(res.warning, { duration: 8000 });
              else toast.success("Progress updated");
              onDone();
            } catch (err) {
              toast.error(errorMessage(err));
            }
          }}
        >
          {add.isPending ? <Loader2 className="animate-spin" /> : null}
          {t("common.save")}
        </Button>
      </DialogFooter>
    </div>
  );
}

export function TaskHistorySheet({
  task,
  onClose,
}: {
  task: { id: string; name: string } | null;
  onClose: () => void;
}) {
  const { data } = useTaskHistory(task?.id ?? null);
  return (
    <Sheet open={!!task} onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-md">
        <SheetHeader>
          <SheetTitle>Progress history</SheetTitle>
          <SheetDescription>{task?.name}</SheetDescription>
        </SheetHeader>
        <ol className="grid gap-3 px-4 pb-8">
          {data?.length === 0 ? (
            <li className="text-muted-foreground text-sm">No updates yet.</li>
          ) : null}
          {data?.map((u) => (
            <li key={u.id} className="rounded-lg border p-3 text-sm">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold tabular-nums">
                  {Number(u.previous_pct)}% → {Number(u.new_pct)}%
                </span>
                <span className="text-muted-foreground text-xs">
                  {formatDate(u.effective_date)}
                </span>
              </div>
              {u.note ? <p className="mt-1">{u.note}</p> : null}
              <p className="text-muted-foreground mt-1 flex flex-wrap items-center gap-2 text-xs">
                {u.created_by_name ?? "—"} · {formatDateTime(u.created_at)}
                {u.is_late ? (
                  <Badge variant="outline">entered late</Badge>
                ) : null}
                {u.photo_file_ids.map((f) => (
                  <button
                    key={f}
                    type="button"
                    className="inline-flex items-center gap-1 underline"
                    onClick={() =>
                      openFile(f).catch((e) => toast.error(errorMessage(e)))
                    }
                  >
                    <Camera className="size-3" /> photo
                  </button>
                ))}
              </p>
            </li>
          ))}
        </ol>
      </SheetContent>
    </Sheet>
  );
}
