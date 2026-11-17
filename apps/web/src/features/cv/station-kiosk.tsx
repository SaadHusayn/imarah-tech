"use client";

import {
  CheckCircle2,
  Loader2,
  LogIn,
  LogOut,
  Pause,
  Play,
  RefreshCw,
  ScanFace,
  TriangleAlert,
  UserX,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { STATION_URL } from "@/features/cv/api";
import { cn } from "@/lib/utils";

type Mode = "entry" | "exit";
type FrameResult = {
  outcome: "matched" | "unknown" | "uncertain" | "no_face" | "multiple_faces";
  worker_name: string | null;
  score: number | null;
  action: string | null;
  streak: number | null;
  needed: number;
  alert: string | null;
  at: string;
  event_sent: boolean;
};
type StationStatus = {
  ready: boolean;
  project_name: string | null;
  model: string;
  enrolled: number;
  members: number;
  backend_ok: boolean;
  auth_error: boolean;
  error: string | null;
  outbox_pending: number;
  last_sync: string | null;
  failures: { worker_id: string; full_name: string | null; reason: string }[];
  recent: {
    worker_name: string | null;
    action: string;
    mode: Mode;
    at: string;
  }[];
};

type Tone = "ok" | "info" | "warn" | "bad" | "idle";
const TONE: Record<Tone, string> = {
  ok: "bg-emerald-600 text-white",
  info: "bg-sky-700 text-white",
  warn: "bg-amber-500 text-black",
  bad: "bg-red-600 text-white",
  idle: "bg-muted text-foreground",
};

const hhmm = (iso: string) =>
  new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

/** What the worker reads on the laptop screen (cv-spec §4.2 A5). */
function describe(r: FrameResult): { tone: Tone; title: string; sub?: string } {
  const name = r.worker_name ?? "Worker";
  switch (r.outcome) {
    case "no_face":
      return {
        tone: "idle",
        title: "Look at the camera",
        sub: "Stand on the marker, one person at a time",
      };
    case "multiple_faces":
      return {
        tone: "warn",
        title: "One person at a time",
        sub: "Others please wait behind the line",
      };
    case "unknown":
      return {
        tone: "bad",
        title: "Not recognized",
        sub: "Please contact the site supervisor",
      };
    case "uncertain":
      return {
        tone: "warn",
        title: "Not sure — hold still",
        sub: "Remove glasses / face the light",
      };
  }
  switch (r.action) {
    case "pending_confirmation":
      return {
        tone: "info",
        title: `Hold still, ${name}`,
        sub: `Checking… ${r.streak ?? 1}/${r.needed}`,
      };
    case "opened":
      return {
        tone: "ok",
        title: `✓ ${name}`,
        sub: `Checked in at ${hhmm(r.at)}`,
      };
    case "closed":
      return {
        tone: "ok",
        title: `✓ ${name}`,
        sub: `Checked out at ${hhmm(r.at)}`,
      };
    case "no_open_session":
      return {
        tone: "ok",
        title: `✓ ${name}`,
        sub: `Checked out at ${hhmm(r.at)} (no check-in found today)`,
      };
    case "ignored_repeat":
      return {
        tone: "ok",
        title: `${name}`,
        sub: "Already recorded — you can go",
      };
    case "entry_while_open":
      return {
        tone: "warn",
        title: `${name}`,
        sub: "Already checked in. Leaving? Switch to EXIT",
      };
    default:
      return { tone: "info", title: name };
  }
}

export function StationKiosk() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [mode, setMode] = useState<Mode>("entry");
  const [running, setRunning] = useState(true);
  const [camError, setCamError] = useState<string | null>(null);
  const [status, setStatus] = useState<StationStatus | null>(null);
  const [reachable, setReachable] = useState<boolean | null>(null);
  const [result, setResult] = useState<FrameResult | null>(null);
  const [latency, setLatency] = useState<number | null>(null);
  const holdUntil = useRef(0);
  const modeRef = useRef(mode);
  const runningRef = useRef(running);

  useEffect(() => {
    modeRef.current = mode;
  }, [mode]);
  useEffect(() => {
    runningRef.current = running;
  }, [running]);

  const loadStatus = useCallback(async () => {
    try {
      const r = await fetch(`${STATION_URL}/status`, { cache: "no-store" });
      setStatus((await r.json()) as StationStatus);
      setReachable(true);
    } catch {
      setReachable(false);
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(loadStatus, 0);
    const id = setInterval(loadStatus, 5000);
    return () => {
      clearTimeout(first);
      clearInterval(id);
    };
  }, [loadStatus]);

  // Laptop webcam (default station camera).
  useEffect(() => {
    let stream: MediaStream | null = null;
    navigator.mediaDevices
      ?.getUserMedia({
        video: {
          width: { ideal: 1280 },
          height: { ideal: 720 },
          facingMode: "user",
        },
        audio: false,
      })
      .then((s) => {
        stream = s;
        if (videoRef.current) {
          videoRef.current.srcObject = s;
          void videoRef.current.play();
        }
      })
      .catch((e: Error) =>
        setCamError(
          e.name === "NotAllowedError" ? "Camera permission denied" : e.message,
        ),
      );
    return () => stream?.getTracks().forEach((t) => t.stop());
  }, []);

  // Capture → send → wait for answer → next frame (never more than one request in flight).
  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      if (stop) return;
      const v = videoRef.current;
      const c = canvasRef.current;
      if (
        !runningRef.current ||
        document.hidden ||
        !v ||
        !c ||
        v.readyState < 2
      ) {
        timer = setTimeout(tick, 500);
        return;
      }
      const w = 640;
      c.width = w;
      c.height = Math.round((v.videoHeight / v.videoWidth) * w) || 360;
      c.getContext("2d")?.drawImage(v, 0, 0, c.width, c.height);
      const blob = await new Promise<Blob | null>((res) =>
        c.toBlob(res, "image/jpeg", 0.85),
      );
      if (blob) {
        const fd = new FormData();
        fd.append("image", blob, "frame.jpg");
        fd.append("mode", modeRef.current);
        const t0 = performance.now();
        try {
          const r = await fetch(`${STATION_URL}/frames`, {
            method: "POST",
            body: fd,
          });
          if (r.ok) {
            const body = (await r.json()) as FrameResult;
            setLatency(Math.round(performance.now() - t0));
            setReachable(true);
            const done = body.event_sent || body.action === "ignored_repeat";
            // keep a success message on screen for a moment so the worker can read it
            if (done) holdUntil.current = Date.now() + 3000;
            if (done || Date.now() > holdUntil.current) setResult(body);
            if (body.event_sent) void loadStatus();
          } else if (r.status === 503) {
            setResult(null);
          }
        } catch {
          setReachable(false);
        }
      }
      timer = setTimeout(tick, 250);
    };
    timer = setTimeout(tick, 500);
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [loadStatus]);

  const view = result
    ? describe(result)
    : {
        tone: "idle" as Tone,
        title: "Ready",
        sub: "Stand in front of the camera",
      };

  return (
    <div className="bg-background flex min-h-dvh flex-col">
      <header className="flex flex-wrap items-center gap-2 border-b px-4 py-2">
        <ScanFace className="size-5" />
        <h1 className="font-semibold">Attendance station</h1>
        <span className="text-muted-foreground text-sm">
          {status?.project_name ?? ""}
        </span>
        <div className="ml-auto flex flex-wrap items-center gap-2 text-xs">
          {reachable === false ? (
            <Badge variant="destructive">station service not running</Badge>
          ) : status ? (
            <>
              <Badge variant={status.backend_ok ? "secondary" : "destructive"}>
                {status.backend_ok
                  ? "backend connected"
                  : status.auth_error
                    ? "API key rejected"
                    : "backend offline"}
              </Badge>
              <Badge variant="outline">
                {status.enrolled} faces · {status.model}
              </Badge>
              {status.outbox_pending ? (
                <Badge variant="outline">
                  {status.outbox_pending} waiting to send
                </Badge>
              ) : null}
              {latency != null ? (
                <Badge variant="outline">{latency} ms</Badge>
              ) : null}
            </>
          ) : null}
          <Button
            variant="ghost"
            size="sm"
            onClick={async () => {
              await fetch(`${STATION_URL}/sync`, { method: "POST" }).catch(
                () => null,
              );
              void loadStatus();
            }}
          >
            <RefreshCw /> Sync
          </Button>
        </div>
      </header>

      <main className="grid flex-1 gap-4 p-4 lg:grid-cols-[1fr_320px]">
        <div className="grid content-start gap-4">
          <div className="grid grid-cols-2 gap-3">
            {(["entry", "exit"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                aria-pressed={mode === m}
                className={cn(
                  "flex items-center justify-center gap-3 rounded-xl border-2 py-4 text-2xl font-bold tracking-wide transition-colors",
                  mode === m
                    ? m === "entry"
                      ? "border-emerald-600 bg-emerald-600 text-white"
                      : "border-sky-700 bg-sky-700 text-white"
                    : "text-muted-foreground hover:bg-muted",
                )}
              >
                {m === "entry" ? (
                  <LogIn className="size-7" />
                ) : (
                  <LogOut className="size-7" />
                )}
                {m === "entry" ? "ENTRY" : "EXIT"}
              </button>
            ))}
          </div>

          <div className="relative overflow-hidden rounded-xl bg-black">
            <video
              ref={videoRef}
              muted
              playsInline
              className="aspect-video w-full -scale-x-100 object-cover"
            />
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <div className="aspect-[3/4] h-3/4 rounded-[45%] border-4 border-white/50" />
            </div>
            {camError ? (
              <div className="absolute inset-0 flex items-center justify-center bg-black/80 p-6 text-center text-white">
                <p>
                  <TriangleAlert className="mx-auto mb-2" /> {camError}. Allow
                  camera access for this page and reload.
                </p>
              </div>
            ) : null}
          </div>

          <div
            className={cn(
              "rounded-xl px-6 py-5 text-center transition-colors",
              TONE[view.tone],
            )}
            aria-live="polite"
          >
            <p className="text-3xl font-bold sm:text-4xl">
              {view.tone === "bad" ? (
                <UserX className="mr-2 inline size-8" />
              ) : null}
              {result?.event_sent ? (
                <CheckCircle2 className="mr-2 inline size-8" />
              ) : null}
              {view.title}
            </p>
            {view.sub ? (
              <p className="mt-1 text-lg opacity-90">{view.sub}</p>
            ) : null}
          </div>
        </div>

        <aside className="grid content-start gap-3">
          <Button variant="outline" onClick={() => setRunning((r) => !r)}>
            {running ? <Pause /> : <Play />}{" "}
            {running ? "Pause scanning" : "Resume scanning"}
          </Button>
          {reachable === false ? (
            <div className="rounded-lg border border-red-300 p-3 text-sm">
              <p className="font-medium">
                Can&apos;t reach the station service at {STATION_URL}
              </p>
              <p className="text-muted-foreground mt-1">
                On this laptop run <code>make station</code> from the project
                folder, then reload.
              </p>
            </div>
          ) : status?.error ? (
            <div className="rounded-lg border border-amber-300 p-3 text-sm">
              {status.error}
            </div>
          ) : null}
          <div className="rounded-lg border p-3">
            <p className="mb-2 text-sm font-medium">Recent</p>
            {status?.recent.length ? (
              <ul className="grid gap-1 text-sm">
                {status.recent.map((r, i) => (
                  <li key={i} className="flex justify-between gap-2">
                    <span className="truncate">{r.worker_name ?? "—"}</span>
                    <span className="text-muted-foreground shrink-0 tabular-nums">
                      {r.mode === "entry" ? "in" : "out"} {hhmm(r.at)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground text-sm">No check-ins yet.</p>
            )}
          </div>
          {status?.failures.length ? (
            <div className="rounded-lg border p-3 text-sm">
              <p className="font-medium">Photos to retake</p>
              <ul className="text-muted-foreground mt-1">
                {status.failures.map((f) => (
                  <li key={f.worker_id}>
                    {f.full_name ?? f.worker_id.slice(0, 8)} —{" "}
                    {f.reason.replaceAll("_", " ")}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {status && !status.ready ? (
            <p className="text-muted-foreground flex items-center gap-2 text-sm">
              <Loader2 className="size-4 animate-spin" /> Waiting for first sync
              with the backend…
            </p>
          ) : null}
        </aside>
      </main>
      <canvas ref={canvasRef} className="hidden" />
    </div>
  );
}
