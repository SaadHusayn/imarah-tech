"use client";

import {
  Loader2,
  Package,
  Pause,
  Pencil,
  Play,
  RotateCcw,
  Save,
  ScanLine,
  Trash2,
  TriangleAlert,
  X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { STATION_URL } from "@/features/cv/api";
import {
  captureJpeg,
  hhmm,
  ServiceDown,
  StationHeader,
  stationError,
  useStationStatus,
  useWebcam,
} from "@/features/cv/station-common";
import { cn } from "@/lib/utils";

type Box = [number, number, number, number];
type Zone = {
  zone_key: string;
  name: string;
  box: Box; // 0-1 fractions
  material_id: string | null;
  material_name?: string | null;
  status?: string | null;
};
type Item = {
  id: number;
  label: string;
  box: Box;
  status: "present" | "used";
  outside_zone: boolean;
};
type MatResult = {
  frame: { w: number; h: number };
  mode: "accurate" | "fast";
  accurate_ready: boolean;
  seconds: number | null;
  labels: string[];
  items: Item[];
  detections: { label: string; box: Box; conf: number }[];
  zones: {
    zone_key: string;
    sees: string;
    status: string;
    label: string | null;
    name: string | null;
  }[];
  counts: { label: string; present: number; used: number }[];
  used: {
    kind: string;
    label: string;
    count?: number;
    zone_key?: string | null;
  }[];
  reported: boolean;
  at: string;
};

const FRAME_WIDTH = 1280;
const ZONE_TONE: Record<string, string> = {
  present: "border-emerald-500 bg-emerald-500/10",
  used: "border-red-600 bg-red-600/10",
  empty: "border-sky-400 bg-sky-400/5",
};

export function MaterialsStation() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const { status, reachable, reload, setReachable } = useStationStatus();
  const { error: camError, size } = useWebcam(videoRef, "environment");
  const [mode, setMode] = useState<"accurate" | "fast">("accurate");
  const [auto, setAuto] = useState(true);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<MatResult | null>(null);
  const [problem, setProblem] = useState<{
    message: string;
    loading: boolean;
  } | null>(null);
  const [zones, setZones] = useState<Zone[]>([]);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Zone[]>([]);
  const [drag, setDrag] = useState<{
    x: number;
    y: number;
    x2: number;
    y2: number;
  } | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const modeRef = useRef(mode);
  const autoRef = useRef(auto);
  const editingRef = useRef(editing);
  const busyRef = useRef(false);
  useEffect(() => {
    modeRef.current = mode;
    autoRef.current = auto;
    editingRef.current = editing;
  }, [mode, auto, editing]);

  const loadZones = useCallback(async () => {
    try {
      const r = await fetch(`${STATION_URL}/materials/zones`, {
        cache: "no-store",
      });
      if (r.ok) setZones((await r.json()) as Zone[]);
    } catch {
      /* status badge shows the service is down */
    }
  }, []);

  useEffect(() => {
    void fetch(`${STATION_URL}/materials/start`, { method: "POST" }).catch(
      () => null,
    );
    const t = setTimeout(loadZones, 0);
    return () => clearTimeout(t);
  }, [loadZones]);

  const scan = useCallback(async () => {
    const v = videoRef.current;
    const c = canvasRef.current;
    if (!v || !c || busyRef.current) return 0;
    const blob = await captureJpeg(v, c, FRAME_WIDTH, 0.8);
    if (!blob) return 500;
    busyRef.current = true;
    setBusy(true);
    const fd = new FormData();
    fd.append("image", blob, "frame.jpg");
    fd.append("mode", modeRef.current);
    try {
      const r = await fetch(`${STATION_URL}/materials/frames`, {
        method: "POST",
        body: fd,
      });
      setReachable(true);
      if (r.ok) {
        const body = (await r.json()) as MatResult;
        setResult(body);
        setProblem(null);
        if (body.used.length) void reload();
        return body.mode === "fast" ? 1000 : 2000;
      }
      setProblem(await stationError(r));
      return 3000;
    } catch {
      setReachable(false);
      return 3000;
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }, [reload, setReachable]);

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      if (stop) return;
      const wait =
        autoRef.current && !editingRef.current && !document.hidden
          ? await scan()
          : 500;
      timer = setTimeout(tick, wait || 500);
    };
    timer = setTimeout(tick, 1000);
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [scan]);

  // ---- zone drawing ----------------------------------------------------------------------
  const frac = (e: React.PointerEvent) => {
    const r = stageRef.current!.getBoundingClientRect();
    return {
      x: Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)),
      y: Math.min(1, Math.max(0, (e.clientY - r.top) / r.height)),
    };
  };
  const nextKey = (list: Zone[]) => {
    for (let i = 1; ; i++)
      if (!list.some((z) => z.zone_key === `Z${i}`)) return `Z${i}`;
  };
  const onDown = (e: React.PointerEvent) => {
    if (!editing) return;
    const p = frac(e);
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
    setDrag({ x: p.x, y: p.y, x2: p.x, y2: p.y });
  };
  const onMove = (e: React.PointerEvent) => {
    if (!drag) return;
    const p = frac(e);
    setDrag({ ...drag, x2: p.x, y2: p.y });
  };
  const onUp = () => {
    if (!drag) return;
    const box: Box = [
      Math.min(drag.x, drag.x2),
      Math.min(drag.y, drag.y2),
      Math.max(drag.x, drag.x2),
      Math.max(drag.y, drag.y2),
    ];
    setDrag(null);
    if (box[2] - box[0] < 0.03 || box[3] - box[1] < 0.03) return; // a click, not a zone
    setDraft((d) => {
      const key = nextKey(d);
      return [
        ...d,
        { zone_key: key, name: `Zone ${key.slice(1)}`, box, material_id: null },
      ];
    });
  };
  const saveZones = async () => {
    setSaveError(null);
    try {
      const r = await fetch(`${STATION_URL}/materials/zones`, {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          zones: draft.map(({ zone_key, name, box, material_id }) => ({
            zone_key,
            name: name.trim() || zone_key,
            box: box.map((v) => Math.round(v * 10000) / 10000),
            material_id,
          })),
        }),
      });
      if (!r.ok) {
        setSaveError((await stationError(r)).message);
        return;
      }
      setZones((await r.json()) as Zone[]);
      setEditing(false);
    } catch {
      setSaveError("Station service not reachable");
    }
  };

  const shown = editing ? draft : zones;
  const zoneState = new Map((result?.zones ?? []).map((z) => [z.zone_key, z]));
  const slot = status?.materials_station;
  const materials = status?.materials ?? [];
  const accurateLoading =
    slot?.accurate === "loading" || slot?.accurate === "idle";

  return (
    <div className="bg-background flex min-h-dvh flex-col">
      <StationHeader
        current="/station/materials"
        status={status}
        reachable={reachable}
        reload={reload}
      >
        {result ? (
          <Badge variant="outline">
            {result.mode} · {result.seconds?.toFixed(1)} s / frame
          </Badge>
        ) : null}
        {slot?.pending_uploads ? (
          <Badge variant="outline">
            {slot.pending_uploads} waiting to send
          </Badge>
        ) : null}
      </StationHeader>

      <main className="grid flex-1 gap-4 p-4 lg:grid-cols-[1fr_360px]">
        <div className="grid content-start gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <div
              className="bg-muted flex gap-1 rounded-lg p-1"
              role="group"
              aria-label="Detection mode"
            >
              {(["accurate", "fast"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={mode === m}
                  onClick={() => setMode(m)}
                  className={cn(
                    "rounded-md px-3 py-1.5 text-sm font-medium",
                    mode === m
                      ? "bg-background shadow-sm"
                      : "text-muted-foreground",
                  )}
                >
                  {m === "accurate" ? "Accurate" : "Fast"}
                </button>
              ))}
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setAuto((a) => !a)}
              disabled={editing}
            >
              {auto ? <Pause /> : <Play />}{" "}
              {auto ? "Pause auto-scan" : "Auto-scan"}
            </Button>
            <Button
              size="sm"
              onClick={() => void scan()}
              disabled={busy || editing}
            >
              {busy ? <Loader2 className="animate-spin" /> : <ScanLine />} Scan
              now
            </Button>
            {!editing ? (
              <Button
                variant="outline"
                size="sm"
                className="ml-auto"
                onClick={() => {
                  setDraft(zones.map((z) => ({ ...z })));
                  setEditing(true);
                }}
              >
                <Pencil /> Edit zones
              </Button>
            ) : (
              <span className="text-muted-foreground ml-auto text-sm">
                Drag on the picture to draw a storage zone
              </span>
            )}
          </div>
          {mode === "accurate" && accurateLoading && slot?.state === "ready" ? (
            <p className="text-muted-foreground flex items-center gap-2 text-sm">
              <Loader2 className="size-4 animate-spin" /> Accurate mode is still
              loading (first time downloads about 1.2 GB) — scanning in fast
              mode meanwhile.
            </p>
          ) : null}

          <div
            ref={stageRef}
            className={cn(
              "relative w-full touch-none overflow-hidden rounded-xl bg-black select-none",
              editing && "cursor-crosshair ring-4 ring-sky-400",
            )}
            style={{ aspectRatio: size ? `${size.w} / ${size.h}` : "16 / 9" }}
            onPointerDown={onDown}
            onPointerMove={onMove}
            onPointerUp={onUp}
          >
            <video
              ref={videoRef}
              muted
              playsInline
              className="absolute inset-0 size-full"
            />
            {shown.map((z) => {
              const st = zoneState.get(z.zone_key);
              return (
                <div
                  key={z.zone_key}
                  className={cn(
                    "pointer-events-none absolute border-2 border-dashed",
                    editing
                      ? "border-sky-400 bg-sky-400/10"
                      : ZONE_TONE[st?.status ?? "empty"],
                  )}
                  style={pos(z.box)}
                >
                  <span className="absolute top-0 left-0 bg-black/70 px-1.5 py-0.5 text-xs text-white">
                    {z.zone_key} {z.name}
                    {!editing && st ? ` · ${st.status}` : ""}
                  </span>
                </div>
              );
            })}
            {!editing && result
              ? result.items.map((it) => (
                  <div
                    key={it.id}
                    className={cn(
                      "pointer-events-none absolute border-2",
                      it.status === "present"
                        ? "border-emerald-400"
                        : "border-red-500",
                    )}
                    style={pos([
                      it.box[0] / result.frame.w,
                      it.box[1] / result.frame.h,
                      it.box[2] / result.frame.w,
                      it.box[3] / result.frame.h,
                    ])}
                  >
                    <span
                      className={cn(
                        "absolute -top-5 left-[-2px] px-1 text-xs font-semibold whitespace-nowrap",
                        it.status === "present"
                          ? "bg-emerald-500 text-black"
                          : "bg-red-600 text-white",
                      )}
                    >
                      #{it.id} {it.label}
                    </span>
                  </div>
                ))
              : null}
            {!editing && result
              ? untracked(result, zones).map((d, i) => (
                  <div
                    key={`d${i}`}
                    className={cn(
                      "pointer-events-none absolute border-2 border-dashed",
                      d.inZone ? "border-amber-400" : "border-zinc-400",
                    )}
                    style={pos([
                      d.box[0] / result.frame.w,
                      d.box[1] / result.frame.h,
                      d.box[2] / result.frame.w,
                      d.box[3] / result.frame.h,
                    ])}
                  >
                    <span
                      className={cn(
                        "absolute -top-5 left-[-2px] px-1 text-xs whitespace-nowrap",
                        d.inZone ? "bg-amber-400 text-black" : "bg-zinc-600 text-white",
                      )}
                    >
                      {d.label} {Math.round(d.conf * 100)}% ·{" "}
                      {d.inZone ? "confirming" : "outside zones, not counted"}
                    </span>
                  </div>
                ))
              : null}
            {busy && !editing ? (
              <span className="absolute top-2 right-2 flex items-center gap-1.5 rounded bg-black/70 px-2 py-1 text-xs text-white">
                <Loader2 className="size-3 animate-spin" /> Scanning…
              </span>
            ) : result && !editing ? (
              <span className="absolute top-2 right-2 rounded bg-black/60 px-2 py-1 text-xs text-white">
                Last scan {new Date(result.at).toLocaleTimeString()} · {result.detections.length} found
              </span>
            ) : null}
            {drag ? (
              <div
                className="pointer-events-none absolute border-2 border-sky-300 bg-sky-300/20"
                style={pos([
                  Math.min(drag.x, drag.x2),
                  Math.min(drag.y, drag.y2),
                  Math.max(drag.x, drag.x2),
                  Math.max(drag.y, drag.y2),
                ])}
              />
            ) : null}
            {camError ? (
              <div className="absolute inset-0 flex items-center justify-center bg-black/80 p-6 text-center text-white">
                <p>
                  <TriangleAlert className="mx-auto mb-2" /> {camError}. Allow
                  camera access for this page and reload.
                </p>
              </div>
            ) : problem && !editing ? (
              <div className="absolute inset-x-0 bottom-0 flex items-center gap-2 bg-black/70 px-4 py-3 text-sm text-white">
                {problem.loading ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : (
                  <TriangleAlert className="size-4" />
                )}
                {problem.loading
                  ? "Loading the materials models… (first time downloads CLIP, ~600 MB)"
                  : problem.message}
              </div>
            ) : null}
          </div>

          {!editing ? (
            <div className="text-muted-foreground flex flex-wrap gap-x-4 gap-y-1 text-xs">
              <span className="flex items-center gap-1.5">
                <span className="inline-block size-3 border-2 border-emerald-400" /> counted (numbered)
              </span>
              <span className="flex items-center gap-1.5">
                <span className="inline-block size-3 border-2 border-dashed border-amber-400" /> seen, confirming (needs{" "}
                {mode === "accurate" ? 2 : 3} scans in a row)
              </span>
              <span className="flex items-center gap-1.5">
                <span className="inline-block size-3 border-2 border-red-500" /> used
              </span>
              <span className="flex items-center gap-1.5">
                <span className="inline-block size-3 border-2 border-dashed border-zinc-400" /> outside every zone — not
                stock
              </span>
            </div>
          ) : null}
          {!editing && materials.length > 0 && !materials.some((m) => m.cv_label) ? (
            <p className="rounded-lg border border-amber-300 p-3 text-sm">
              No material has a <b>camera label</b> yet, so the camera looks for its defaults and can&apos;t link what it
              sees to your stock. In the web app open Materials → edit e.g. OPC Cement → Camera label{" "}
              <code>cement bags</code>, then press Sync here — or tie a zone to a material in Edit zones.
            </p>
          ) : null}
          {editing ? (
            <div className="grid gap-2 rounded-lg border p-3">
              {draft.length ? (
                draft.map((z, i) => (
                  <div
                    key={z.zone_key}
                    className="grid grid-cols-[2.5rem_1fr_1fr_auto] items-center gap-2"
                  >
                    <span className="text-sm font-medium">{z.zone_key}</span>
                    <Input
                      aria-label={`Name of ${z.zone_key}`}
                      value={z.name}
                      maxLength={60}
                      onChange={(e) =>
                        setDraft((d) =>
                          d.map((x, j) =>
                            j === i ? { ...x, name: e.target.value } : x,
                          ),
                        )
                      }
                    />
                    <select
                      aria-label={`Material in ${z.zone_key}`}
                      className="border-input bg-background h-9 rounded-md border px-2 text-sm"
                      value={z.material_id ?? ""}
                      onChange={(e) =>
                        setDraft((d) =>
                          d.map((x, j) =>
                            j === i
                              ? { ...x, material_id: e.target.value || null }
                              : x,
                          ),
                        )
                      }
                    >
                      <option value="">Any (by camera label)</option>
                      {materials.map((m) => (
                        <option key={m.material_id} value={m.material_id}>
                          {m.name}
                        </option>
                      ))}
                    </select>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Delete ${z.zone_key}`}
                      onClick={() =>
                        setDraft((d) => d.filter((_, j) => j !== i))
                      }
                    >
                      <Trash2 />
                    </Button>
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground text-sm">
                  No zones. Without zones the whole picture counts as the
                  storage area.
                </p>
              )}
              {saveError ? (
                <p className="text-destructive text-sm">{saveError}</p>
              ) : null}
              <div className="flex gap-2">
                <Button size="sm" onClick={() => void saveZones()}>
                  <Save /> Save zones
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setEditing(false)}
                >
                  <X /> Cancel
                </Button>
              </div>
            </div>
          ) : null}
        </div>

        <aside className="grid content-start gap-3">
          {reachable === false ? <ServiceDown /> : null}
          {status?.error ? (
            <div className="rounded-lg border border-amber-300 p-3 text-sm">
              {status.error}
            </div>
          ) : null}

          <div className="rounded-lg border p-3">
            <p className="mb-2 flex items-center gap-2 text-sm font-medium">
              <Package className="size-4" /> In view now
            </p>
            {result?.counts.length ? (
              <table className="w-full text-sm">
                <thead className="text-muted-foreground text-left text-xs">
                  <tr>
                    <th className="font-normal">Material</th>
                    <th className="text-right font-normal">Present</th>
                    <th className="text-right font-normal">Used</th>
                  </tr>
                </thead>
                <tbody>
                  {result.counts.map((c) => (
                    <tr key={c.label}>
                      <td>{c.label}</td>
                      <td className="text-right tabular-nums">{c.present}</td>
                      <td className="text-right tabular-nums">{c.used}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-muted-foreground text-sm">
                Nothing counted yet.
              </p>
            )}
            {result ? (
              <p className="text-muted-foreground mt-2 text-xs">
                Looking for: {result.labels.join(", ")}. Set camera labels on
                materials in the web app (Materials → catalogue).
              </p>
            ) : null}
          </div>

          <div className="rounded-lg border p-3">
            <p className="mb-2 text-sm font-medium">
              Sent as suggested consumption
            </p>
            {slot?.recent.length ? (
              <ul className="grid gap-1 text-sm">
                {(
                  slot.recent as (MatResult["used"][number] & { at: string })[]
                ).map((u, i) => (
                  <li key={i} className="flex justify-between gap-2">
                    <span className="truncate">
                      {u.kind === "items"
                        ? `${u.count} × ${u.label}`
                        : `${u.label} zone emptied`}
                      {u.zone_key ? ` (${u.zone_key})` : ""}
                    </span>
                    <span className="text-muted-foreground shrink-0 tabular-nums">
                      {hhmm(u.at)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground text-sm">
                Nothing used yet. Take an item out of a zone: after a few scans
                it is marked used and the site manager is asked to confirm the
                consumption.
              </p>
            )}
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={async () => {
              if (
                !window.confirm(
                  "Forget all item numbers and zone history for this camera?",
                )
              )
                return;
              await fetch(`${STATION_URL}/materials/reset`, {
                method: "POST",
              }).catch(() => null);
              setResult(null);
            }}
          >
            <RotateCcw /> Start a fresh count
          </Button>
          {slot?.state === "error" ? (
            <div className="rounded-lg border border-red-300 p-3 text-sm">
              {slot.error}
            </div>
          ) : null}
        </aside>
      </main>
      <canvas ref={canvasRef} className="hidden" />
    </div>
  );
}

function iou(a: number[], b: number[]) {
  const inter =
    Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) *
    Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  const union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter;
  return union > 0 ? inter / union : 0;
}

/** Detections not (yet) matched to a numbered item: being confirmed, or outside every zone. */
function untracked(r: MatResult, zones: Zone[]) {
  return (r.detections ?? [])
    .filter((d) => !r.items.some((it) => iou(it.box, d.box) > 0.5))
    .map((d) => {
      const cx = (d.box[0] + d.box[2]) / 2 / r.frame.w;
      const cy = (d.box[1] + d.box[3]) / 2 / r.frame.h;
      const inZone =
        zones.length === 0 || zones.some((z) => z.box[0] <= cx && cx <= z.box[2] && z.box[1] <= cy && cy <= z.box[3]);
      return { ...d, inZone };
    });
}

function pos([x1, y1, x2, y2]: Box | number[]) {
  return {
    left: `${x1 * 100}%`,
    top: `${y1 * 100}%`,
    width: `${(x2 - x1) * 100}%`,
    height: `${(y2 - y1) * 100}%`,
  };
}
