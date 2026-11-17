"use client";

import {
  AlertOctagon,
  Camera,
  HardHat,
  Loader2,
  Plus,
  ShieldAlert,
  UserX,
} from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { EmptyState } from "@/components/empty-state";
import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { PageSpinner } from "@/components/route-params";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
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
  type Incident,
  type Violation,
  useCreateViolation,
  useIncidents,
  useSafetySummary,
  useSaveIncident,
  useUpdateViolation,
  useViolations,
} from "@/features/safety/api";
import { useWorkers } from "@/features/workers/api";
import { errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDateTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import {
  INCIDENT_STATUS,
  INCIDENT_TYPE,
  SEVERITY,
  VIOLATION_STATUS,
  VIOLATION_TYPE,
  entries,
} from "@/lib/labels";
import { cn } from "@/lib/utils";

type ViolationType = Violation["violation_types"][number];

function nowLocalInput(): string {
  const d = new Date();
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
}
const toIso = (local: string) => new Date(local).toISOString();

export function ProjectSafety({ projectId }: { projectId: string }) {
  const role = useAuth((s) => s.user?.role);
  const canEdit = role === "org_admin" || role === "site_manager";
  const [filter, setFilter] = useState<"open" | "all" | "anonymous">("open");
  const summary = useSafetySummary(projectId);
  const violations = useViolations(
    projectId,
    filter === "open"
      ? { status: "open" }
      : filter === "anonymous"
        ? { anonymous: true }
        : {},
  );
  const incidents = useIncidents(projectId);
  const [selected, setSelected] = useState<Violation | null>(null);
  const [logging, setLogging] = useState(false);
  const [incident, setIncident] = useState<{
    open: boolean;
    incident?: Incident;
  }>({ open: false });
  const s = summary.data;

  return (
    <div className="grid gap-5">
      {s ? (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile
            label="PPE compliance (30 days)"
            value={
              s.compliance_pct != null ? `${Number(s.compliance_pct)}%` : "—"
            }
          />
          <Tile
            label="Open violations"
            value={String(s.open_violations)}
            warn={s.open_violations > 0}
          />
          <Tile
            label="Open incidents"
            value={String(s.open_incidents)}
            warn={s.open_incidents > 0}
          />
          <Tile
            label="Days since last injury"
            value={
              s.days_since_last_injury != null
                ? String(s.days_since_last_injury)
                : "No injuries"
            }
          />
        </div>
      ) : null}

      {s && s.violations > 0 ? (
        <div className="grid gap-4 lg:grid-cols-3">
          <Breakdown title="By gear" rows={s.by_type} />
          <Breakdown title="By employer" rows={s.by_contractor} />
          <Breakdown
            title="Repeat offenders"
            rows={s.repeat_offenders}
            empty="None"
          />
        </div>
      ) : null}

      <section className="grid gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold">PPE violations</h2>
          <div className="flex flex-wrap gap-2">
            <NativeSelect
              className="w-40"
              value={filter}
              onChange={(e) => setFilter(e.target.value as typeof filter)}
              aria-label="Filter"
            >
              <option value="open">Open</option>
              <option value="anonymous">Not identified</option>
              <option value="all">All</option>
            </NativeSelect>
            {canEdit ? (
              <Button onClick={() => setLogging(true)}>
                <Plus /> Log violation
              </Button>
            ) : null}
          </div>
        </div>
        {violations.isLoading ? (
          <PageSpinner />
        ) : violations.data?.length ? (
          <ul className="divide-y rounded-xl border">
            {violations.data.map((v) => (
              <li key={v.id}>
                <button
                  type="button"
                  className="hover:bg-muted/50 flex w-full items-center gap-3 px-3 py-2 text-left"
                  onClick={() => setSelected(v)}
                >
                  <div className="bg-muted flex size-12 shrink-0 items-center justify-center overflow-hidden rounded-md">
                    {v.snapshot_thumb_url ? (
                      // eslint-disable-next-line @next/next/no-img-element -- presigned URL
                      <img
                        src={v.snapshot_thumb_url}
                        alt=""
                        className="size-full object-cover"
                      />
                    ) : (
                      <HardHat className="text-muted-foreground size-5" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
                      {v.violation_types
                        .map((x) => VIOLATION_TYPE[x])
                        .join(", ")}
                      {v.source === "cv" ? (
                        <Badge variant="secondary">CV</Badge>
                      ) : null}
                    </p>
                    <p className="text-muted-foreground truncate text-xs">
                      {v.worker_name ?? (
                        <span className="inline-flex items-center gap-1">
                          <UserX className="size-3" /> not identified
                        </span>
                      )}
                      {v.contractor_name ? ` · ${v.contractor_name}` : ""} ·{" "}
                      {formatDateTime(v.detected_at)}
                    </p>
                  </div>
                  <StatusBadge status={v.status} labels={VIOLATION_STATUS} />
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            icon={HardHat}
            title="No violations"
            description={filter === "open" ? "Nothing open." : undefined}
          />
        )}
      </section>

      <section className="grid gap-3">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">Incidents</h2>
          {canEdit ? (
            <Button
              variant="outline"
              onClick={() => setIncident({ open: true })}
            >
              <AlertOctagon /> Report incident
            </Button>
          ) : null}
        </div>
        {incidents.data?.length ? (
          <ul className="divide-y rounded-xl border">
            {incidents.data.map((i) => (
              <li key={i.id}>
                <button
                  type="button"
                  className="hover:bg-muted/50 flex w-full items-center gap-3 px-3 py-2 text-left"
                  onClick={() => setIncident({ open: true, incident: i })}
                >
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium">
                      {INCIDENT_TYPE[i.type]} ·{" "}
                      <span
                        className={cn(
                          ["high", "critical"].includes(i.severity) &&
                            "text-red-600",
                        )}
                      >
                        {SEVERITY[i.severity]}
                      </span>
                    </p>
                    <p className="text-muted-foreground truncate text-xs">
                      {formatDateTime(i.occurred_at)}
                      {i.location ? ` · ${i.location}` : ""} · {i.description}
                    </p>
                  </div>
                  <StatusBadge status={i.status} labels={INCIDENT_STATUS} />
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState icon={ShieldAlert} title="No incidents recorded" />
        )}
      </section>

      <ViolationSheet
        projectId={projectId}
        violation={selected}
        canEdit={canEdit}
        onClose={() => setSelected(null)}
      />
      <LogViolationDialog
        projectId={projectId}
        open={logging}
        onClose={() => setLogging(false)}
      />
      <IncidentDialog
        projectId={projectId}
        {...incident}
        canEdit={canEdit}
        onClose={() => setIncident({ open: false })}
      />
    </div>
  );
}

function Tile({
  label,
  value,
  warn,
}: {
  label: string;
  value: string;
  warn?: boolean;
}) {
  return (
    <div
      className={cn(
        "bg-muted rounded-lg p-3",
        warn && "bg-red-50 dark:bg-red-950",
      )}
    >
      <p className="text-muted-foreground text-xs">{label}</p>
      <p className="text-lg font-semibold tabular-nums">{value}</p>
    </div>
  );
}

function Breakdown({
  title,
  rows,
  empty,
}: {
  title: string;
  rows: { key: string; label: string; count: number }[];
  empty?: string;
}) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle className="text-sm">{title}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-2 text-sm">
        {rows.length === 0 ? (
          <p className="text-muted-foreground">{empty ?? "—"}</p>
        ) : null}
        {rows.map((r) => (
          <div key={r.key} className="grid gap-1">
            <div className="flex justify-between">
              <span className="truncate">{r.label}</span>
              <span className="tabular-nums">{r.count}</span>
            </div>
            <div className="bg-muted h-1.5 overflow-hidden rounded-full">
              <div
                className="h-full bg-red-500"
                style={{ width: `${(r.count / max) * 100}%` }}
              />
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

function ViolationSheet({
  projectId,
  violation,
  canEdit,
  onClose,
}: {
  projectId: string;
  violation: Violation | null;
  canEdit: boolean;
  onClose: () => void;
}) {
  return (
    <Sheet open={!!violation} onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-md">
        {violation ? (
          <ViolationDetail
            key={violation.id}
            projectId={projectId}
            v={violation}
            canEdit={canEdit}
            onDone={onClose}
          />
        ) : null}
      </SheetContent>
    </Sheet>
  );
}

function ViolationDetail({
  projectId,
  v,
  canEdit,
  onDone,
}: {
  projectId: string;
  v: Violation;
  canEdit: boolean;
  onDone: () => void;
}) {
  const update = useUpdateViolation(projectId);
  const onSite = useWorkers({ page: 1, project_id: projectId });
  const [worker, setWorker] = useState(v.worker_id ?? "");
  const [note, setNote] = useState(v.resolution_note ?? "");
  const act = async (
    body: Parameters<typeof update.mutateAsync>[0]["body"],
    ok: string,
  ) => {
    try {
      await update.mutateAsync({ id: v.id, body });
      toast.success(ok);
      onDone();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };
  const terminal = v.status === "resolved" || v.status === "dismissed";

  return (
    <>
      <SheetHeader>
        <SheetTitle>
          {v.violation_types.map((x) => VIOLATION_TYPE[x]).join(", ")}
        </SheetTitle>
        <SheetDescription>
          {formatDateTime(v.detected_at)} ·{" "}
          {v.source === "cv"
            ? `camera ${v.camera_id ?? ""}`
            : "logged manually"}
        </SheetDescription>
      </SheetHeader>
      <div className="grid gap-4 px-4 pb-8">
        {v.snapshot_file_id ? (
          <button
            type="button"
            onClick={() =>
              openFile(v.snapshot_file_id!).catch((e) =>
                toast.error(errorMessage(e)),
              )
            }
          >
            {/* eslint-disable-next-line @next/next/no-img-element -- presigned URL */}
            <img
              src={v.snapshot_thumb_url ?? ""}
              alt="Snapshot"
              className="w-full rounded-lg border"
            />
          </button>
        ) : null}
        <div className="flex items-center gap-2">
          <StatusBadge status={v.status} labels={VIOLATION_STATUS} />
          {v.id_confidence ? (
            <span className="text-muted-foreground text-xs">
              match {Math.round(Number(v.id_confidence) * 100)}%
            </span>
          ) : null}
        </div>
        {v.description ? <p className="text-sm">{v.description}</p> : null}
        {canEdit && v.status !== "dismissed" ? (
          <FormField
            label="Person"
            htmlFor="vio_worker"
            hint={
              v.worker_id
                ? undefined
                : "Not identified — tag the worker if you know who it was."
            }
          >
            <div className="flex gap-2">
              <NativeSelect
                id="vio_worker"
                value={worker}
                onChange={(e) => setWorker(e.target.value)}
              >
                <option value="">Not identified</option>
                {onSite.data?.items.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.full_name}
                  </option>
                ))}
                {v.worker_id &&
                !onSite.data?.items.some((w) => w.id === v.worker_id) ? (
                  <option value={v.worker_id}>{v.worker_name}</option>
                ) : null}
              </NativeSelect>
              <Button
                variant="outline"
                disabled={worker === (v.worker_id ?? "") || update.isPending}
                onClick={() =>
                  act({ worker_id: worker || null }, "Worker tagged")
                }
              >
                Save
              </Button>
            </div>
          </FormField>
        ) : (
          <p className="text-sm">Person: {v.worker_name ?? "not identified"}</p>
        )}
        {canEdit && !terminal ? (
          <>
            <FormField label="Note" htmlFor="vio_note">
              <Textarea
                id="vio_note"
                rows={2}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="e.g. warned, helmet issued"
              />
            </FormField>
            <div className="flex flex-wrap gap-2">
              {v.status === "open" ? (
                <Button
                  variant="outline"
                  onClick={() =>
                    act(
                      { status: "acknowledged", resolution_note: note || null },
                      "Acknowledged",
                    )
                  }
                >
                  Acknowledge
                </Button>
              ) : null}
              <Button
                onClick={() =>
                  act(
                    { status: "resolved", resolution_note: note || null },
                    "Resolved",
                  )
                }
              >
                Resolve
              </Button>
              <Button
                variant="ghost"
                onClick={() =>
                  act(
                    {
                      status: "dismissed",
                      resolution_note: note || "False alarm",
                    },
                    "Dismissed",
                  )
                }
              >
                Dismiss (false alarm)
              </Button>
            </div>
          </>
        ) : v.resolution_note ? (
          <p className="text-muted-foreground text-sm">
            Note: {v.resolution_note}
          </p>
        ) : null}
      </div>
    </>
  );
}

function LogViolationDialog({
  projectId,
  open,
  onClose,
}: {
  projectId: string;
  open: boolean;
  onClose: () => void;
}) {
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Log PPE violation</DialogTitle>
          <DialogDescription>
            Leave the person blank if you don&apos;t know who it was.
          </DialogDescription>
        </DialogHeader>
        {open ? (
          <LogViolationForm projectId={projectId} onDone={onClose} />
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

function LogViolationForm({
  projectId,
  onDone,
}: {
  projectId: string;
  onDone: () => void;
}) {
  const create = useCreateViolation(projectId);
  const onSite = useWorkers({ page: 1, project_id: projectId });
  const [types, setTypes] = useState<ViolationType[]>(["no_helmet"]);
  const [worker, setWorker] = useState("");
  const [when, setWhen] = useState(nowLocalInput());
  const [desc, setDesc] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  return (
    <div className="grid gap-4">
      <div className="grid grid-cols-2 gap-2">
        {entries(VIOLATION_TYPE).map(([k, l]) => (
          <label key={k} className="flex items-center gap-2 text-sm">
            <Checkbox
              checked={types.includes(k)}
              onCheckedChange={(c) =>
                setTypes(c ? [...types, k] : types.filter((x) => x !== k))
              }
            />
            {l}
          </label>
        ))}
      </div>
      <FormField label="Person" htmlFor="lv_worker">
        <NativeSelect
          id="lv_worker"
          value={worker}
          onChange={(e) => setWorker(e.target.value)}
        >
          <option value="">Not identified</option>
          {onSite.data?.items.map((w) => (
            <option key={w.id} value={w.id}>
              {w.full_name}
            </option>
          ))}
        </NativeSelect>
      </FormField>
      <FormField label="When" htmlFor="lv_when">
        <Input
          id="lv_when"
          type="datetime-local"
          value={when}
          onChange={(e) => setWhen(e.target.value)}
        />
      </FormField>
      <FormField label="Description" htmlFor="lv_desc">
        <Input
          id="lv_desc"
          value={desc}
          onChange={(e) => setDesc(e.target.value)}
        />
      </FormField>
      <FormField label="Photo (optional)" htmlFor="lv_photo">
        <Input
          id="lv_photo"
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
          disabled={types.length === 0 || !when || create.isPending}
          onClick={async () => {
            try {
              await create.mutateAsync({
                body: {
                  violation_types: types,
                  worker_id: worker || null,
                  detected_at: toIso(when),
                  description: desc.trim() || null,
                },
                photo: fileRef.current?.files?.[0] ?? null,
              });
              toast.success("Violation logged");
              onDone();
            } catch (err) {
              toast.error(errorMessage(err));
            }
          }}
        >
          {create.isPending ? <Loader2 className="animate-spin" /> : <Camera />}{" "}
          Log
        </Button>
      </DialogFooter>
    </div>
  );
}

function IncidentDialog({
  projectId,
  open,
  incident,
  canEdit,
  onClose,
}: {
  projectId: string;
  open: boolean;
  incident?: Incident;
  canEdit: boolean;
  onClose: () => void;
}) {
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {incident
              ? `${INCIDENT_TYPE[incident.type]} — ${INCIDENT_STATUS[incident.status]}`
              : "Report incident"}
          </DialogTitle>
          <DialogDescription>
            {incident
              ? formatDateTime(incident.occurred_at)
              : "Accidents, injuries and near misses."}
          </DialogDescription>
        </DialogHeader>
        {open ? (
          <IncidentForm
            key={incident?.id ?? "new"}
            projectId={projectId}
            incident={incident}
            canEdit={canEdit}
            onDone={onClose}
          />
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

function IncidentForm({
  projectId,
  incident,
  canEdit,
  onDone,
}: {
  projectId: string;
  incident?: Incident;
  canEdit: boolean;
  onDone: () => void;
}) {
  const save = useSaveIncident(projectId);
  const onSite = useWorkers({ page: 1, project_id: projectId });
  const closed = incident?.status === "closed";
  const editable = canEdit && !closed;
  const [f, setF] = useState({
    type: incident?.type ?? "near_miss",
    severity: incident?.severity ?? "low",
    when: incident ? incident.occurred_at.slice(0, 16) : nowLocalInput(),
    location: incident?.location ?? "",
    description: incident?.description ?? "",
    action: incident?.immediate_action ?? "",
  });
  const [involved, setInvolved] = useState<Record<string, string>>(
    Object.fromEntries(
      (incident?.workers ?? []).map((w) => [
        w.worker_id,
        w.injury_description ?? "",
      ]),
    ),
  );
  const fileRef = useRef<HTMLInputElement>(null);
  const people = new Map<string, string>(
    (incident?.workers ?? []).map((w) => [w.worker_id, w.full_name]),
  );
  for (const w of onSite.data?.items ?? []) people.set(w.id, w.full_name);
  const workers = Object.entries(involved).map(
    ([worker_id, injury_description]) => ({
      worker_id,
      injury_description: injury_description || null,
    }),
  );

  const submit = async (status?: Incident["status"]) => {
    try {
      if (incident) {
        await save.mutateAsync({
          id: incident.id,
          body: status
            ? { status }
            : {
                severity: f.severity,
                location: f.location || null,
                description: f.description,
                immediate_action: f.action || null,
                workers,
              },
          photo: fileRef.current?.files?.[0] ?? null,
        });
      } else {
        await save.mutateAsync({
          body: {
            type: f.type,
            severity: f.severity,
            occurred_at: toIso(f.when),
            location: f.location || null,
            description: f.description,
            immediate_action: f.action || null,
            workers,
          },
          photo: fileRef.current?.files?.[0] ?? null,
        });
      }
      toast.success(
        status
          ? `Marked ${INCIDENT_STATUS[status].toLowerCase()}`
          : "Incident saved",
      );
      onDone();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="grid max-h-[70vh] gap-4 overflow-y-auto px-0.5">
      <div className="grid grid-cols-2 gap-3">
        <FormField label="Type" htmlFor="in_type">
          <NativeSelect
            id="in_type"
            disabled={!!incident}
            value={f.type}
            onChange={(e) =>
              setF({ ...f, type: e.target.value as Incident["type"] })
            }
          >
            {entries(INCIDENT_TYPE).map(([k, l]) => (
              <option key={k} value={k}>
                {l}
              </option>
            ))}
          </NativeSelect>
        </FormField>
        <FormField label="Severity" htmlFor="in_sev">
          <NativeSelect
            id="in_sev"
            disabled={!editable}
            value={f.severity}
            onChange={(e) =>
              setF({ ...f, severity: e.target.value as Incident["severity"] })
            }
          >
            {entries(SEVERITY).map(([k, l]) => (
              <option key={k} value={k}>
                {l}
              </option>
            ))}
          </NativeSelect>
        </FormField>
        {!incident ? (
          <FormField label="When" htmlFor="in_when">
            <Input
              id="in_when"
              type="datetime-local"
              value={f.when}
              onChange={(e) => setF({ ...f, when: e.target.value })}
            />
          </FormField>
        ) : null}
        <FormField label="Location on site" htmlFor="in_loc">
          <Input
            id="in_loc"
            disabled={!editable}
            value={f.location}
            onChange={(e) => setF({ ...f, location: e.target.value })}
          />
        </FormField>
      </div>
      <FormField label="What happened" htmlFor="in_desc">
        <Textarea
          id="in_desc"
          rows={3}
          disabled={!editable}
          value={f.description}
          onChange={(e) => setF({ ...f, description: e.target.value })}
        />
      </FormField>
      <FormField label="Immediate action taken" htmlFor="in_act">
        <Textarea
          id="in_act"
          rows={2}
          disabled={!editable}
          value={f.action}
          onChange={(e) => setF({ ...f, action: e.target.value })}
        />
      </FormField>
      <div className="grid gap-2">
        <p className="text-sm font-medium">Workers involved</p>
        {[...people.entries()].map(([id, name]) => (
          <div key={id} className="flex items-center gap-2">
            <Checkbox
              disabled={!editable}
              checked={id in involved}
              onCheckedChange={(c) =>
                setInvolved((cur) => {
                  const next = { ...cur };
                  if (c) next[id] = "";
                  else delete next[id];
                  return next;
                })
              }
            />
            <span className="w-36 truncate text-sm">{name}</span>
            {id in involved ? (
              <Input
                disabled={!editable}
                placeholder="Injury (if any)"
                value={involved[id]}
                onChange={(e) =>
                  setInvolved({ ...involved, [id]: e.target.value })
                }
              />
            ) : null}
          </div>
        ))}
      </div>
      {incident?.photo_file_ids.length ? (
        <div className="flex flex-wrap gap-2">
          {incident.photo_file_ids.map((fid) => (
            <Button
              key={fid}
              variant="outline"
              size="sm"
              onClick={() =>
                openFile(fid).catch((e) => toast.error(errorMessage(e)))
              }
            >
              <Camera /> photo
            </Button>
          ))}
        </div>
      ) : null}
      {editable ? (
        <FormField label="Add photo" htmlFor="in_photo">
          <Input
            id="in_photo"
            ref={fileRef}
            type="file"
            accept="image/*"
            capture="environment"
          />
        </FormField>
      ) : null}
      <DialogFooter className="flex-wrap">
        {incident && canEdit && incident.status === "open" ? (
          <Button
            variant="outline"
            disabled={save.isPending}
            onClick={() => submit("investigating")}
          >
            Start investigation
          </Button>
        ) : null}
        {incident && canEdit && !closed ? (
          <Button
            variant="outline"
            disabled={save.isPending}
            onClick={() => submit("closed")}
          >
            Close incident
          </Button>
        ) : null}
        {editable ? (
          <Button
            disabled={!f.description.trim() || save.isPending}
            onClick={() => submit()}
          >
            {save.isPending ? <Loader2 className="animate-spin" /> : null}
            {t("common.save")}
          </Button>
        ) : null}
      </DialogFooter>
    </div>
  );
}
