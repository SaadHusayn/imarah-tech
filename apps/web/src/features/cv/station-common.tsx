"use client";

/**
 * Shared bits of the three station pages (D-061): attendance, safety gear, materials.
 * Every page talks only to the local CV station service (STATION_URL), never to the backend.
 */
import { HardHat, Package, RefreshCw, ScanFace } from "lucide-react";
import Link from "next/link";
import { type RefObject, useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { STATION_URL } from "@/features/cv/api";
import { cn } from "@/lib/utils";

export type SlotStatus = {
  state: "idle" | "loading" | "ready" | "error";
  accurate: "none" | "idle" | "loading" | "ready" | "error";
  error: string | null;
  load_seconds: number | null;
  camera_id: string;
  pending_uploads: number;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- per-page shapes
  recent: any[];
  last_seconds?: number | null;
};

export type StationMaterial = {
  material_id: string;
  name: string;
  unit: string;
  cv_label: string | null;
  units_per_item: string;
};

export type StationStatus = {
  ready: boolean;
  project_name: string | null;
  model: string;
  camera_id: string;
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
    mode: "entry" | "exit";
    at: string;
  }[];
  required_ppe: string[];
  materials: StationMaterial[];
  safety: SlotStatus;
  materials_station: SlotStatus;
};

export const hhmm = (iso: string) =>
  new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

export function useStationStatus(everyMs = 5000) {
  const [status, setStatus] = useState<StationStatus | null>(null);
  const [reachable, setReachable] = useState<boolean | null>(null);
  const reload = useCallback(async () => {
    try {
      const r = await fetch(`${STATION_URL}/status`, { cache: "no-store" });
      setStatus((await r.json()) as StationStatus);
      setReachable(true);
    } catch {
      setReachable(false);
    }
  }, []);
  useEffect(() => {
    const first = setTimeout(reload, 0);
    const id = setInterval(reload, everyMs);
    return () => {
      clearTimeout(first);
      clearInterval(id);
    };
  }, [reload, everyMs]);
  return { status, reachable, reload, setReachable };
}

/** Laptop webcam into `videoRef`. `facing` user = attendance (selfie), environment = site. */
export function useWebcam(
  videoRef: RefObject<HTMLVideoElement | null>,
  facing: "user" | "environment",
) {
  const [error, setError] = useState<string | null>(null);
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);
  useEffect(() => {
    let stream: MediaStream | null = null;
    const video = videoRef.current;
    const onMeta = () => {
      if (video?.videoWidth)
        setSize({ w: video.videoWidth, h: video.videoHeight });
    };
    video?.addEventListener("loadedmetadata", onMeta);
    navigator.mediaDevices
      ?.getUserMedia({
        video: {
          width: { ideal: 1280 },
          height: { ideal: 720 },
          facingMode: facing,
        },
        audio: false,
      })
      .then((s) => {
        stream = s;
        if (video) {
          video.srcObject = s;
          void video.play();
        }
      })
      .catch((e: Error) =>
        setError(
          e.name === "NotAllowedError" ? "Camera permission denied" : e.message,
        ),
      );
    return () => {
      video?.removeEventListener("loadedmetadata", onMeta);
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, [videoRef, facing]);
  return { error, size };
}

/** Current video frame as a JPEG, `width` px wide. */
export async function captureJpeg(
  video: HTMLVideoElement,
  canvas: HTMLCanvasElement,
  width: number,
  quality = 0.85,
): Promise<Blob | null> {
  if (video.readyState < 2 || !video.videoWidth) return null;
  canvas.width = width;
  canvas.height = Math.round((video.videoHeight / video.videoWidth) * width);
  canvas.getContext("2d")?.drawImage(video, 0, 0, canvas.width, canvas.height);
  return new Promise((res) => canvas.toBlob(res, "image/jpeg", quality));
}

/** Error body of a station 503: {detail: {message, loading}} or {detail: "..."}. */
export async function stationError(
  r: Response,
): Promise<{ message: string; loading: boolean }> {
  try {
    const body = (await r.json()) as {
      detail?: string | { message: string; loading: boolean };
    };
    if (typeof body.detail === "string")
      return { message: body.detail, loading: false };
    if (body.detail) return body.detail;
  } catch {
    /* not JSON */
  }
  return { message: `Station error ${r.status}`, loading: false };
}

const PAGES = [
  { href: "/station/attendance", label: "Attendance", icon: ScanFace },
  { href: "/station/safety", label: "Safety gear", icon: HardHat },
  { href: "/station/materials", label: "Materials", icon: Package },
] as const;

export function StationHeader({
  current,
  status,
  reachable,
  reload,
  children,
}: {
  current: (typeof PAGES)[number]["href"];
  status: StationStatus | null;
  reachable: boolean | null;
  reload: () => Promise<void>;
  children?: React.ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-center gap-2 border-b px-4 py-2">
      <nav
        className="bg-muted flex gap-1 rounded-lg p-1"
        aria-label="Station pages"
      >
        {PAGES.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={current === href ? "page" : undefined}
            className={cn(
              "flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
              current === href
                ? "bg-background text-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            <Icon className="size-4" />
            <span className="hidden sm:inline">{label}</span>
          </Link>
        ))}
      </nav>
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
            {children}
          </>
        ) : null}
        <Button
          variant="ghost"
          size="sm"
          onClick={async () => {
            await fetch(`${STATION_URL}/sync`, { method: "POST" }).catch(
              () => null,
            );
            void reload();
          }}
        >
          <RefreshCw /> Sync
        </Button>
      </div>
    </header>
  );
}

export function ServiceDown() {
  return (
    <div className="rounded-lg border border-red-300 p-3 text-sm">
      <p className="font-medium">
        Can&apos;t reach the station service at {STATION_URL}
      </p>
      <p className="text-muted-foreground mt-1">
        On this laptop run <code>make station</code> from the project folder,
        then reload.
      </p>
    </div>
  );
}
