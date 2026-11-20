"use client";

import {
  HardHat,
  Loader2,
  Pause,
  Play,
  ShieldAlert,
  TriangleAlert,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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

type Person = {
  track_id: number;
  box: [number, number, number, number];
  state: "ok" | "pending" | "violation" | "too_far";
  missing: string[];
  seconds_left: number | null;
  worker_name: string | null;
};
type SafetyResult = {
  frame: { w: number; h: number };
  required: string[];
  people: Person[];
  sent: {
    track_id: number;
    violations: string[];
    worker_name: string | null;
    at: string;
  }[];
  at: string;
};

const BOX: Record<Person["state"], string> = {
  ok: "border-emerald-500",
  pending: "border-amber-400",
  violation: "border-red-600",
  too_far: "border-zinc-400 border-dashed",
};
const TAG: Record<Person["state"], string> = {
  ok: "bg-emerald-600 text-white",
  pending: "bg-amber-400 text-black",
  violation: "bg-red-600 text-white",
  too_far: "bg-zinc-500 text-white",
};
const FRAME_WIDTH = 960;
const GAP_MS = 400; // ~2 fps on this laptop's CPU (cv-spec S1: 1-2 fps)

const gear = (g: string) => g.replace("no_", "").toUpperCase();

function label(p: Person): string {
  const who = p.worker_name ?? `#${p.track_id}`;
  switch (p.state) {
    case "ok":
      return `${who} · OK`;
    case "too_far":
      return `${who} · too far to check`;
    case "pending":
      return `${who} · no ${p.missing.join(" + ")} · ${Math.ceil(p.seconds_left ?? 0)}s`;
    case "violation":
      return `${who} · NO ${p.missing.map(gear).join(" + ")}`;
  }
}

export function SafetyStation() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const { status, reachable, reload, setReachable } = useStationStatus();
  const { error: camError, size } = useWebcam(videoRef, "environment");
  const [running, setRunning] = useState(true);
  const [result, setResult] = useState<SafetyResult | null>(null);
  const [problem, setProblem] = useState<{
    message: string;
    loading: boolean;
  } | null>(null);
  const [latency, setLatency] = useState<number | null>(null);
  const runningRef = useRef(running);
  useEffect(() => {
    runningRef.current = running;
  }, [running]);

  // Ask the station to load the model as soon as the page opens.
  useEffect(() => {
    void fetch(`${STATION_URL}/safety/start`, { method: "POST" }).catch(
      () => null,
    );
  }, []);

  // capture → send → answer → next frame (one request in flight)
  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      if (stop) return;
      const v = videoRef.current;
      const c = canvasRef.current;
      if (!runningRef.current || document.hidden || !v || !c) {
        timer = setTimeout(tick, 500);
        return;
      }
      const blob = await captureJpeg(v, c, FRAME_WIDTH);
      let wait = GAP_MS;
      if (blob) {
        const fd = new FormData();
        fd.append("image", blob, "frame.jpg");
        const t0 = performance.now();
        try {
          const r = await fetch(`${STATION_URL}/safety/frames`, {
            method: "POST",
            body: fd,
          });
          setReachable(true);
          if (r.ok) {
            const body = (await r.json()) as SafetyResult;
            setLatency(Math.round(performance.now() - t0));
            setResult(body);
            setProblem(null);
            if (body.sent.length) void reload();
          } else {
            setProblem(await stationError(r));
            setResult(null);
            wait = 2000;
          }
        } catch {
          setReachable(false);
          wait = 3000;
        }
      }
      timer = setTimeout(tick, wait);
    };
    timer = setTimeout(tick, 500);
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [reload, setReachable]);

  const required = status?.required_ppe ?? [];
  const slot = status?.safety;
  const people = result?.people ?? [];
  const counts = {
    violation: people.filter((p) => p.state === "violation").length,
    pending: people.filter((p) => p.state === "pending").length,
    ok: people.filter((p) => p.state === "ok").length,
  };

  return (
    <div className="bg-background flex min-h-dvh flex-col">
      <StationHeader
        current="/station/safety"
        status={status}
        reachable={reachable}
        reload={reload}
      >
        {status ? (
          <>
            <Badge variant="outline">{status.enrolled} faces for ID</Badge>
            {slot?.pending_uploads ? (
              <Badge variant="outline">
                {slot.pending_uploads} waiting to send
              </Badge>
            ) : null}
            {latency != null ? (
              <Badge variant="outline">{latency} ms</Badge>
            ) : null}
          </>
        ) : null}
      </StationHeader>

      <main className="grid flex-1 gap-4 p-4 lg:grid-cols-[1fr_340px]">
        <div className="grid content-start gap-3">
          <div
            className="relative w-full overflow-hidden rounded-xl bg-black"
            style={{ aspectRatio: size ? `${size.w} / ${size.h}` : "16 / 9" }}
          >
            <video
              ref={videoRef}
              muted
              playsInline
              className="absolute inset-0 size-full"
            />
            {result
              ? people.map((p) => {
                  const [x1, y1, x2, y2] = p.box;
                  const { w, h } = result.frame;
                  return (
                    <div
                      key={p.track_id}
                      className={cn(
                        "absolute rounded-sm border-[3px]",
                        BOX[p.state],
                      )}
                      style={{
                        left: `${(x1 / w) * 100}%`,
                        top: `${(y1 / h) * 100}%`,
                        width: `${((x2 - x1) / w) * 100}%`,
                        height: `${((y2 - y1) / h) * 100}%`,
                      }}
                    >
                      <span
                        className={cn(
                          "absolute -top-6 left-[-3px] rounded px-1.5 py-0.5 text-xs font-semibold whitespace-nowrap",
                          TAG[p.state],
                        )}
                      >
                        {label(p)}
                      </span>
                    </div>
                  );
                })
              : null}
            {camError ? (
              <div className="absolute inset-0 flex items-center justify-center bg-black/80 p-6 text-center text-white">
                <p>
                  <TriangleAlert className="mx-auto mb-2" /> {camError}. Allow
                  camera access for this page and reload.
                </p>
              </div>
            ) : problem ? (
              <div className="absolute inset-x-0 bottom-0 flex items-center gap-2 bg-black/70 px-4 py-3 text-sm text-white">
                {problem.loading ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : (
                  <TriangleAlert className="size-4" />
                )}
                {problem.loading
                  ? "Loading the safety-gear model… (first time takes a minute)"
                  : problem.message}
              </div>
            ) : null}
          </div>

          <div className="grid grid-cols-3 gap-3 text-center">
            <Tile label="Violations" value={counts.violation} tone="bad" />
            <Tile label="Checking" value={counts.pending} tone="warn" />
            <Tile label="Wearing gear" value={counts.ok} tone="ok" />
          </div>
        </div>

        <aside className="grid content-start gap-3">
          <Button variant="outline" onClick={() => setRunning((r) => !r)}>
            {running ? <Pause /> : <Play />} {running ? "Pause" : "Resume"}
          </Button>
          {reachable === false ? <ServiceDown /> : null}
          {status?.error ? (
            <div className="rounded-lg border border-amber-300 p-3 text-sm">
              {status.error}
            </div>
          ) : null}

          <div className="rounded-lg border p-3 text-sm">
            <p className="mb-1 flex items-center gap-2 font-medium">
              <HardHat className="size-4" /> Checked on this project
            </p>
            {required.length ? (
              <p>
                {required
                  .map((g) => g[0].toUpperCase() + g.slice(1))
                  .join(" + ")}
              </p>
            ) : (
              <p className="text-amber-700 dark:text-amber-400">
                No helmet or vest is required for this project, so nothing is
                reported. Turn them on in Project → Settings → Required safety gear,
                then press Sync.
              </p>
            )}
            <p className="text-muted-foreground mt-2">
              A violation is sent after the item is missing for 5 s in a row;
              the same person is not reported again for the same item for 10
              min. People too far away are not judged.
            </p>
          </div>

          <div className="rounded-lg border p-3">
            <p className="mb-2 flex items-center gap-2 text-sm font-medium">
              <ShieldAlert className="size-4" /> Sent to the Safety tab
            </p>
            {slot?.recent.length ? (
              <ul className="grid gap-1 text-sm">
                {(slot.recent as SafetyResult["sent"]).map((r, i) => (
                  <li key={i} className="flex justify-between gap-2">
                    <span className="truncate">
                      {r.worker_name ?? "Unidentified"} ·{" "}
                      {r.violations.map(gear).join(", ")}
                    </span>
                    <span className="text-muted-foreground shrink-0 tabular-nums">
                      {hhmm(r.at)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground text-sm">
                No violations yet.
              </p>
            )}
          </div>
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

function Tile({
  label,
  value,
  tone,
}: {
  label: string;
  value: number;
  tone: "ok" | "warn" | "bad";
}) {
  return (
    <div
      className={cn(
        "rounded-xl border px-3 py-3",
        value > 0 && tone === "bad" && "border-red-600 bg-red-600 text-white",
        value > 0 &&
          tone === "warn" &&
          "border-amber-400 bg-amber-400 text-black",
      )}
    >
      <p className="text-3xl font-bold tabular-nums">{value}</p>
      <p className="text-sm opacity-80">{label}</p>
    </div>
  );
}
