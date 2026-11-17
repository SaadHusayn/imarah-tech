"use client";

import {
  CalendarDays,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Loader2,
  Lock,
  Save,
  ScanFace,
  Search,
  Users,
} from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { EmptyState } from "@/components/empty-state";
import { NativeSelect } from "@/components/native-select";
import { PageSpinner } from "@/components/route-params";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  type AttendanceStatus,
  type RecordIn,
  type Sheet,
  type SheetRow,
  useSaveSheet,
  useSheet,
} from "@/features/attendance/api";
import { CvStrip, SightingsSheet } from "@/features/cv/cv-ui";
import { WorkerAvatar } from "@/features/workers/worker-avatar";
import { errorMessage } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import { todayISO } from "@/lib/forms";
import { ATTENDANCE_FLAG, TRADE } from "@/lib/labels";
import { cn } from "@/lib/utils";

const STATUSES: {
  value: AttendanceStatus;
  short: string;
  label: string;
  on: string;
}[] = [
  {
    value: "present",
    short: "P",
    label: "Present",
    on: "bg-emerald-600 text-white border-emerald-600",
  },
  {
    value: "absent",
    short: "A",
    label: "Absent",
    on: "bg-red-600 text-white border-red-600",
  },
  {
    value: "half_day",
    short: "½",
    label: "Half day",
    on: "bg-amber-500 text-white border-amber-500",
  },
  {
    value: "leave",
    short: "L",
    label: "Leave",
    on: "bg-sky-600 text-white border-sky-600",
  },
];

type Draft = {
  status: AttendanceStatus;
  check_in: string;
  check_out: string;
  overtime_hours: string;
  notes: string;
};

function shiftDay(iso: string, delta: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + delta));
  return dt.toISOString().slice(0, 10);
}

export function AttendancePage({ projectId }: { projectId: string }) {
  const [day, setDay] = useState(todayISO());
  const { data, isLoading, isFetching, dataUpdatedAt } = useSheet(
    projectId,
    day,
  );
  const today = todayISO();

  return (
    <div className="grid gap-4">
      <CvStrip projectId={projectId} />
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="outline"
          size="icon"
          aria-label="Previous day"
          onClick={() => setDay(shiftDay(day, -1))}
        >
          <ChevronLeft />
        </Button>
        <div className="relative">
          <CalendarDays className="text-muted-foreground pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2" />
          <Input
            type="date"
            className="w-44 pl-8"
            value={day}
            max={today}
            onChange={(e) => e.target.value && setDay(e.target.value)}
            aria-label="Date"
          />
        </div>
        <Button
          variant="outline"
          size="icon"
          aria-label="Next day"
          disabled={day >= today}
          onClick={() => setDay(shiftDay(day, 1))}
        >
          <ChevronRight />
        </Button>
        {day !== today ? (
          <Button variant="ghost" size="sm" onClick={() => setDay(today)}>
            Today
          </Button>
        ) : null}
        <span className="text-muted-foreground ml-auto text-sm">
          {formatDate(day)}
        </span>
        {isFetching ? (
          <Loader2 className="text-muted-foreground size-4 animate-spin" />
        ) : null}
      </div>

      {isLoading || !data ? (
        <PageSpinner />
      ) : data.rows.length === 0 && data.summary.assigned > 0 ? (
        <SummaryOnly sheet={data} />
      ) : data.rows.length === 0 ? (
        <EmptyState
          icon={Users}
          title="Nobody assigned on this date"
          description="Assign workers to the project from the Workers tab."
        />
      ) : (
        // Remount when the server data changes so local edits start from the saved state.
        <SheetEditor
          key={`${day}:${dataUpdatedAt}`}
          projectId={projectId}
          sheet={data}
        />
      )}
    </div>
  );
}

function SummaryOnly({ sheet }: { sheet: Sheet }) {
  const s = sheet.summary;
  return (
    <Card>
      <CardContent className="grid grid-cols-2 gap-3 text-center sm:grid-cols-5">
        {[
          ["Assigned", s.assigned],
          ["Present", s.present],
          ["Half day", s.half_day],
          ["Absent", s.absent],
          ["Leave", s.leave],
        ].map(([l, v]) => (
          <div key={l} className="bg-muted rounded-lg p-3">
            <p className="text-2xl font-semibold tabular-nums">{v}</p>
            <p className="text-muted-foreground text-xs">{l}</p>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

function initialDraft(row: SheetRow, sheet: Sheet): Draft {
  const r = row.record;
  return {
    status: r?.status ?? "present",
    check_in: r ? (r.check_in ?? "") : sheet.default_check_in,
    check_out: r ? (r.check_out ?? "") : sheet.default_check_out,
    overtime_hours: r ? String(Number(r.overtime_hours)) : "0",
    notes: r?.notes ?? "",
  };
}

function SheetEditor({
  projectId,
  sheet,
}: {
  projectId: string;
  sheet: Sheet;
}) {
  const save = useSaveSheet(projectId, sheet.date);
  const [drafts, setDrafts] = useState<Record<string, Draft>>(() =>
    Object.fromEntries(
      sheet.rows.map((r) => [r.worker_id, initialDraft(r, sheet)]),
    ),
  );
  const [touched, setTouched] = useState<Set<string>>(new Set());
  const [expanded, setExpanded] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [contractor, setContractor] = useState("");
  const [scansFor, setScansFor] = useState<{ id: string; name: string } | null>(
    null,
  );

  const editable = sheet.editable;
  const contractors = useMemo(() => {
    const m = new Map<string, string>();
    for (const r of sheet.rows)
      if (r.contractor_id)
        m.set(r.contractor_id, r.contractor_name ?? "Contractor");
    return [...m.entries()];
  }, [sheet.rows]);
  const flagged = (r: SheetRow) => (r.record?.flags.length ?? 0) > 0;
  const visible = sheet.rows
    .filter(
      (r) =>
        (!q || r.full_name.toLowerCase().includes(q.toLowerCase())) &&
        (!contractor ||
          (contractor === "direct"
            ? !r.contractor_id
            : r.contractor_id === contractor)),
    )
    // rows the camera flagged for review go on top
    .sort((a, b) => Number(flagged(b)) - Number(flagged(a)));
  const editableRows = sheet.rows.filter((r) => !r.locked);
  const unmarked = sheet.rows.filter((r) => !r.record && !r.locked).length;
  const dirty = touched.size > 0 || (editable && unmarked > 0);

  const counts = { present: 0, absent: 0, half_day: 0, leave: 0 } as Record<
    AttendanceStatus,
    number
  >;
  for (const r of sheet.rows) counts[drafts[r.worker_id].status] += 1;

  const update = (id: string, patch: Partial<Draft>) => {
    setDrafts((d) => ({ ...d, [id]: { ...d[id], ...patch } }));
    setTouched((t) => new Set(t).add(id));
  };
  const setAll = (status: AttendanceStatus) => {
    setDrafts((d) => {
      const next = { ...d };
      for (const r of visible)
        if (!r.locked) next[r.worker_id] = { ...next[r.worker_id], status };
      return next;
    });
    setTouched(
      (t) =>
        new Set([
          ...t,
          ...visible.filter((r) => !r.locked).map((r) => r.worker_id),
        ]),
    );
  };

  const onSave = async () => {
    const records: RecordIn[] = editableRows.map((r) => {
      const d = drafts[r.worker_id];
      const working = d.status === "present" || d.status === "half_day";
      return {
        worker_id: r.worker_id,
        status: d.status,
        check_in: working ? d.check_in || null : null,
        check_out: working ? d.check_out || null : null,
        overtime_hours: working ? d.overtime_hours || "0" : "0",
        notes: d.notes.trim() || null,
      };
    });
    try {
      await save.mutateAsync(records);
      toast.success(`Attendance saved for ${formatDate(sheet.date)}`);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="grid gap-3 pb-24">
      {!editable ? (
        <Alert>
          <Lock />
          <AlertDescription>
            {sheet.is_future
              ? "You can't mark attendance for a future date."
              : "View only — attendance is marked by the site manager."}
          </AlertDescription>
        </Alert>
      ) : editableRows.length < sheet.rows.length ? (
        <Alert>
          <Lock />
          <AlertDescription>
            Some rows are locked because payroll for this day has been
            finalized.
          </AlertDescription>
        </Alert>
      ) : unmarked > 0 ? (
        <p className="text-muted-foreground text-sm">
          {unmarked} worker{unmarked === 1 ? "" : "s"} not marked yet —
          defaulted to <strong>Present</strong>. Change the exceptions and save.
        </p>
      ) : null}

      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="text-muted-foreground pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2" />
          <Input
            placeholder="Search worker"
            className="pl-8"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        {contractors.length > 0 ? (
          <NativeSelect
            className="sm:w-52"
            value={contractor}
            onChange={(e) => setContractor(e.target.value)}
            aria-label="Employer"
          >
            <option value="">All employers</option>
            <option value="direct">Direct hires</option>
            {contractors.map(([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </NativeSelect>
        ) : null}
        {editable ? (
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setAll("present")}
            >
              All present
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setAll("absent")}
            >
              All absent
            </Button>
          </div>
        ) : null}
      </div>

      <ul className="divide-y rounded-xl border">
        {visible.map((row) => {
          const d = drafts[row.worker_id];
          const locked = row.locked || !editable;
          const working = d.status === "present" || d.status === "half_day";
          const open = expanded === row.worker_id;
          return (
            <li
              key={row.worker_id}
              className={cn(
                "p-3",
                touched.has(row.worker_id) && "bg-primary/5",
              )}
            >
              <div className="flex flex-wrap items-center gap-3">
                <WorkerAvatar name={row.full_name} src={row.photo_thumb_url} />
                <div className="min-w-0 flex-1">
                  <p className="flex items-center gap-2 truncate text-sm font-medium">
                    {row.full_name}
                    {row.record?.source === "cv" ? (
                      <Badge
                        variant="secondary"
                        title="Marked by face recognition"
                      >
                        CV
                        {row.record.cv_confidence
                          ? ` ${Number(row.record.cv_confidence).toFixed(2)}`
                          : ""}
                      </Badge>
                    ) : null}
                    {row.record?.flags.map((f) => (
                      <Badge
                        key={f}
                        variant="outline"
                        className="border-amber-500 text-amber-700 dark:text-amber-400"
                      >
                        {ATTENDANCE_FLAG[f] ?? f}
                      </Badge>
                    ))}
                    {!row.record && editable ? (
                      <Badge variant="outline">not saved</Badge>
                    ) : null}
                    {row.locked ? (
                      <Lock
                        className="text-muted-foreground size-3.5"
                        aria-label="Locked"
                      />
                    ) : null}
                  </p>
                  <p className="text-muted-foreground truncate text-xs">
                    {TRADE[row.trade]} · {row.contractor_name ?? "Direct hire"}
                    {working && d.check_in
                      ? ` · ${d.check_in}–${d.check_out || "?"}`
                      : ""}
                    {working && Number(d.overtime_hours) > 0
                      ? ` · OT ${d.overtime_hours}h`
                      : ""}
                  </p>
                </div>
                <div
                  className="flex gap-1"
                  role="radiogroup"
                  aria-label={`Status for ${row.full_name}`}
                >
                  {STATUSES.map((s) => (
                    <button
                      key={s.value}
                      type="button"
                      role="radio"
                      aria-checked={d.status === s.value}
                      aria-label={s.label}
                      title={s.label}
                      disabled={locked}
                      onClick={() => update(row.worker_id, { status: s.value })}
                      className={cn(
                        "size-10 rounded-lg border text-sm font-semibold transition-colors disabled:opacity-60 sm:size-9",
                        d.status === s.value
                          ? s.on
                          : "bg-background hover:bg-muted",
                      )}
                    >
                      {s.short}
                    </button>
                  ))}
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`Camera scans for ${row.full_name}`}
                    title="Camera scans"
                    onClick={() =>
                      setScansFor({ id: row.worker_id, name: row.full_name })
                    }
                  >
                    <ScanFace />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label="Times and overtime"
                    aria-expanded={open}
                    disabled={!working}
                    onClick={() => setExpanded(open ? null : row.worker_id)}
                  >
                    <ChevronDown
                      className={cn(
                        "transition-transform",
                        open && "rotate-180",
                      )}
                    />
                  </Button>
                </div>
              </div>
              {open && working ? (
                <div className="mt-3 grid grid-cols-3 gap-2 sm:max-w-md sm:pl-12">
                  <label className="grid gap-1 text-xs">
                    In
                    <Input
                      type="time"
                      disabled={locked}
                      value={d.check_in}
                      onChange={(e) =>
                        update(row.worker_id, { check_in: e.target.value })
                      }
                    />
                  </label>
                  <label className="grid gap-1 text-xs">
                    Out
                    <Input
                      type="time"
                      disabled={locked}
                      value={d.check_out}
                      onChange={(e) =>
                        update(row.worker_id, { check_out: e.target.value })
                      }
                    />
                  </label>
                  <label className="grid gap-1 text-xs">
                    OT hours
                    <Input
                      inputMode="decimal"
                      disabled={locked}
                      value={d.overtime_hours}
                      onChange={(e) =>
                        update(row.worker_id, {
                          overtime_hours: e.target.value.replace(/[^\d.]/g, ""),
                        })
                      }
                    />
                  </label>
                  <label className="col-span-3 grid gap-1 text-xs">
                    Note
                    <Input
                      disabled={locked}
                      value={d.notes}
                      onChange={(e) =>
                        update(row.worker_id, { notes: e.target.value })
                      }
                    />
                  </label>
                </div>
              ) : null}
            </li>
          );
        })}
        {visible.length === 0 ? (
          <li className="text-muted-foreground p-6 text-center text-sm">
            No workers match.
          </li>
        ) : null}
      </ul>

      <SightingsSheet
        projectId={projectId}
        day={sheet.date}
        worker={scansFor}
        onClose={() => setScansFor(null)}
      />

      <div className="bg-background/95 supports-backdrop-filter:bg-background/80 fixed inset-x-0 bottom-0 z-20 border-t backdrop-blur lg:left-60">
        <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3 sm:px-6">
          <div className="text-muted-foreground flex flex-1 flex-wrap gap-x-3 text-xs sm:text-sm">
            <span>
              <strong className="text-emerald-600">{counts.present}</strong> P
            </span>
            <span>
              <strong className="text-amber-600">{counts.half_day}</strong> ½
            </span>
            <span>
              <strong className="text-red-600">{counts.absent}</strong> A
            </span>
            <span>
              <strong className="text-sky-600">{counts.leave}</strong> L
            </span>
            <span>of {sheet.rows.length}</span>
          </div>
          {editable ? (
            <Button
              onClick={onSave}
              disabled={!dirty || save.isPending || editableRows.length === 0}
            >
              {save.isPending ? <Loader2 className="animate-spin" /> : <Save />}
              Save day
            </Button>
          ) : null}
        </div>
      </div>
    </div>
  );
}
