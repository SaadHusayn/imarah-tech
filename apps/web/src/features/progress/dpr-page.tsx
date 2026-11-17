"use client";

import {
  ArrowLeft,
  Camera,
  Loader2,
  Lock,
  Plus,
  Send,
  Trash2,
  Undo2,
} from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { PageSpinner } from "@/components/route-params";
import { StatusBadge } from "@/components/status-badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { openFile } from "@/features/insurance/api";
import {
  type Dpr,
  type IssueIn,
  useDpr,
  useDprPhoto,
  useReopenDpr,
  useSaveDpr,
  useSubmitDpr,
} from "@/features/progress/api";
import { errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate, formatDateTime } from "@/lib/format";
import { ISSUE_CATEGORY, MATERIAL_UNIT, WEATHER, entries } from "@/lib/labels";

export function DprPage({
  projectId,
  day,
}: {
  projectId: string;
  day: string;
}) {
  const { data, isLoading, dataUpdatedAt } = useDpr(projectId, day);
  if (isLoading || !data) return <PageSpinner />;
  return <DprView key={dataUpdatedAt} projectId={projectId} dpr={data} />;
}

function DprView({ projectId, dpr }: { projectId: string; dpr: Dpr }) {
  const isAdmin = useAuth((s) => s.user?.role === "org_admin");
  const save = useSaveDpr(projectId, dpr.report_date);
  const submit = useSubmitDpr(projectId, dpr.report_date);
  const reopen = useReopenDpr(projectId, dpr.report_date);
  const photo = useDprPhoto(projectId, dpr.report_date);
  const [summary, setSummary] = useState(dpr.summary ?? "");
  const [weather, setWeather] = useState<string>(dpr.weather ?? "");
  const [issues, setIssues] = useState<IssueIn[]>(dpr.issues);
  const [reason, setReason] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const editable = dpr.editable;
  const m = dpr.manpower;

  const body = () => ({
    summary: summary.trim() || null,
    weather: (weather || null) as Dpr["weather"],
    issues: issues.filter((i) => i.description.trim()),
  });
  const onSave = async () => {
    try {
      await save.mutateAsync(body());
      toast.success("Draft saved");
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };
  const onSubmit = async () => {
    try {
      const saved = await save.mutateAsync(body());
      await submit.mutateAsync(saved.id!);
      toast.success("Report submitted");
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="grid gap-4 pb-20">
      <Link
        href={`/projects/${projectId}/reports`}
        className="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm"
      >
        <ArrowLeft className="size-4" /> Daily reports
      </Link>
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-semibold">
          Daily report · {formatDate(dpr.report_date)}
        </h2>
        {dpr.status ? (
          <StatusBadge
            status={dpr.status}
            labels={{ draft: "Draft", submitted: "Submitted" }}
          />
        ) : (
          <Badge variant="outline">Not started</Badge>
        )}
        {dpr.is_late ? <Badge variant="outline">written late</Badge> : null}
      </div>
      {dpr.status === "submitted" ? (
        <Alert>
          <Lock />
          <AlertDescription>
            Submitted {formatDateTime(dpr.submitted_at)}. Manpower and materials
            are frozen as they were at submission.
          </AlertDescription>
        </Alert>
      ) : dpr.reopen_reason ? (
        <Alert>
          <Undo2 />
          <AlertDescription>
            Reopened by admin: {dpr.reopen_reason}
          </AlertDescription>
        </Alert>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Manpower</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 text-sm">
            <p>
              <strong className="text-lg tabular-nums">
                {m.total_present}
              </strong>{" "}
              present
              {m.total_half_day ? ` · ${m.total_half_day} half day` : ""} ·{" "}
              {m.absent} absent · {m.leave} leave
            </p>
            <div className="grid gap-1">
              {m.by_trade.map((g) => (
                <div key={g.label} className="flex justify-between">
                  <span className="text-muted-foreground">{g.label}</span>
                  <span className="tabular-nums">{g.present + g.half_day}</span>
                </div>
              ))}
            </div>
            {m.by_employer.length ? (
              <div className="grid gap-1 border-t pt-2">
                {m.by_employer.map((g) => (
                  <div key={g.label} className="flex justify-between">
                    <span className="text-muted-foreground">{g.label}</span>
                    <span className="tabular-nums">
                      {g.present + g.half_day}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-muted-foreground">
                No attendance saved for this day.
              </p>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Materials used</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-1 text-sm">
            {dpr.materials_used.length ? (
              dpr.materials_used.map((x) => (
                <div key={x.material_id} className="flex justify-between">
                  <span>{x.name}</span>
                  <span className="tabular-nums">
                    {Number(x.quantity)} {MATERIAL_UNIT[x.unit]}
                  </span>
                </div>
              ))
            ) : (
              <p className="text-muted-foreground">No consumption recorded.</p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Work progress</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-1 text-sm">
          {dpr.task_updates.length ? (
            dpr.task_updates.map((u) => (
              <div key={u.id} className="flex justify-between gap-2">
                <span>{u.task_name}</span>
                <span className="tabular-nums">
                  {Number(u.previous_pct)}% →{" "}
                  <strong>{Number(u.new_pct)}%</strong>
                </span>
              </div>
            ))
          ) : (
            <p className="text-muted-foreground">
              No task progress recorded for this day (update it from the
              Progress tab).
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Report</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4">
          <FormField label="Summary of work done" htmlFor="dpr_summary">
            <Textarea
              id="dpr_summary"
              rows={4}
              disabled={!editable}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
            />
          </FormField>
          <FormField label="Weather" htmlFor="dpr_weather" className="sm:w-56">
            <NativeSelect
              id="dpr_weather"
              disabled={!editable}
              value={weather}
              onChange={(e) => setWeather(e.target.value)}
            >
              <option value="">—</option>
              {entries(WEATHER).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <div className="grid gap-2">
            <p className="text-sm font-medium">Issues / delays</p>
            {issues.map((iss, idx) => (
              <div key={idx} className="flex gap-2">
                <NativeSelect
                  className="w-44"
                  disabled={!editable}
                  value={iss.category}
                  onChange={(e) =>
                    setIssues(
                      issues.map((x, i) =>
                        i === idx
                          ? {
                              ...x,
                              category: e.target.value as IssueIn["category"],
                            }
                          : x,
                      ),
                    )
                  }
                  aria-label="Category"
                >
                  {entries(ISSUE_CATEGORY).map(([k, l]) => (
                    <option key={k} value={k}>
                      {l}
                    </option>
                  ))}
                </NativeSelect>
                <Input
                  disabled={!editable}
                  value={iss.description}
                  onChange={(e) =>
                    setIssues(
                      issues.map((x, i) =>
                        i === idx ? { ...x, description: e.target.value } : x,
                      ),
                    )
                  }
                  aria-label="Description"
                />
                {editable ? (
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label="Remove issue"
                    onClick={() =>
                      setIssues(issues.filter((_, i) => i !== idx))
                    }
                  >
                    <Trash2 />
                  </Button>
                ) : null}
              </div>
            ))}
            {editable ? (
              <Button
                variant="outline"
                size="sm"
                className="w-fit"
                onClick={() =>
                  setIssues([...issues, { category: "other", description: "" }])
                }
              >
                <Plus /> Add issue
              </Button>
            ) : issues.length === 0 ? (
              <p className="text-muted-foreground text-sm">None.</p>
            ) : null}
          </div>
          <div className="grid gap-2">
            <p className="text-sm font-medium">Photos</p>
            <div className="flex flex-wrap gap-2">
              {dpr.photos.map((p) => (
                <Button
                  key={p.file_id}
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    openFile(p.file_id).catch((e) =>
                      toast.error(errorMessage(e)),
                    )
                  }
                >
                  <Camera /> {p.caption ?? "photo"}
                </Button>
              ))}
              {editable && dpr.id ? (
                <>
                  <input
                    ref={fileRef}
                    type="file"
                    accept="image/*"
                    capture="environment"
                    className="hidden"
                    onChange={async (e) => {
                      const f = e.target.files?.[0];
                      e.target.value = "";
                      if (!f || !dpr.id) return;
                      try {
                        await photo.mutateAsync({ id: dpr.id, file: f });
                        toast.success("Photo added");
                      } catch (err) {
                        toast.error(errorMessage(err));
                      }
                    }}
                  />
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={photo.isPending}
                    onClick={() => fileRef.current?.click()}
                  >
                    {photo.isPending ? (
                      <Loader2 className="animate-spin" />
                    ) : (
                      <Plus />
                    )}{" "}
                    Add photo
                  </Button>
                </>
              ) : editable ? (
                <span className="text-muted-foreground text-xs">
                  Save the draft once to add photos.
                </span>
              ) : null}
            </div>
          </div>
        </CardContent>
      </Card>

      {editable ? (
        <div className="bg-background/95 fixed inset-x-0 bottom-0 z-20 border-t backdrop-blur lg:left-60">
          <div className="mx-auto flex max-w-6xl justify-end gap-2 px-4 py-3 sm:px-6">
            <Button
              variant="outline"
              disabled={save.isPending}
              onClick={onSave}
            >
              Save draft
            </Button>
            <Button
              disabled={!summary.trim() || save.isPending || submit.isPending}
              onClick={onSubmit}
            >
              {submit.isPending ? (
                <Loader2 className="animate-spin" />
              ) : (
                <Send />
              )}{" "}
              Submit
            </Button>
          </div>
        </div>
      ) : dpr.status === "submitted" && isAdmin && dpr.id ? (
        <Card>
          <CardContent className="flex flex-col gap-2 sm:flex-row">
            <Input
              placeholder="Reason to reopen"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
            <Button
              variant="outline"
              disabled={reason.trim().length < 3 || reopen.isPending}
              onClick={async () => {
                try {
                  await reopen.mutateAsync({
                    id: dpr.id!,
                    reason: reason.trim(),
                  });
                  toast.success("Report reopened");
                } catch (err) {
                  toast.error(errorMessage(err));
                }
              }}
            >
              <Undo2 /> Reopen
            </Button>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
