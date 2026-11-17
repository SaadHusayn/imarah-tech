"use client";

import { Camera, CameraOff, ImageOff } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { useCvStatus, useSightings } from "@/features/cv/api";
import { useAuth } from "@/lib/auth/store";
import { formatDate } from "@/lib/format";
import { SIGHTING_NOTE } from "@/lib/labels";

/** Camera online/offline + photos the station couldn't enroll. Hidden when no device serves the project. */
export function CvStrip({ projectId }: { projectId: string }) {
  const { data } = useCvStatus(projectId);
  const isAdmin = useAuth((s) => s.user?.role === "org_admin");
  if (!data || data.devices === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border px-3 py-2 text-sm">
      <span className="font-medium">Face attendance</span>
      {data.cameras.length === 0 ? (
        <Badge variant="outline">station not started</Badge>
      ) : null}
      {data.cameras.map((c) => (
        <Badge
          key={c.camera_id}
          variant={c.online ? "secondary" : "destructive"}
        >
          {c.online ? <Camera /> : <CameraOff />} {c.camera_id}{" "}
          {c.online ? "online" : "offline"}
        </Badge>
      ))}
      {!data.cv_enabled ? (
        <span className="text-muted-foreground text-xs">
          End-of-day auto-absent is off
          {isAdmin ? " (turn on in Settings tab)" : ""}.
        </span>
      ) : null}
      {data.enrollment_failures.length ? (
        <span className="flex items-center gap-1 text-xs text-amber-700 dark:text-amber-400">
          <ImageOff className="size-3.5" />
          Retake photo:{" "}
          {data.enrollment_failures.map((f, i) => (
            <span key={f.worker_id}>
              {i ? ", " : ""}
              <Link className="underline" href={`/workers/${f.worker_id}`}>
                {f.full_name}
              </Link>
            </span>
          ))}
        </span>
      ) : null}
    </div>
  );
}

export function SightingsSheet({
  projectId,
  day,
  worker,
  onClose,
}: {
  projectId: string;
  day: string;
  worker: { id: string; name: string } | null;
  onClose: () => void;
}) {
  const { data } = useSightings(projectId, day, worker?.id ?? null);
  return (
    <Sheet open={!!worker} onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-md">
        <SheetHeader>
          <SheetTitle>Camera scans</SheetTitle>
          <SheetDescription>
            {worker?.name} · {formatDate(day)}
          </SheetDescription>
        </SheetHeader>
        <ol className="grid gap-2 px-4 pb-8">
          {data?.length === 0 ? (
            <li className="text-muted-foreground text-sm">
              No scans this day.
            </li>
          ) : null}
          {data?.map((s) => (
            <li key={s.id} className="rounded-lg border p-3 text-sm">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium">
                  {new Date(s.seen_at).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                    second: "2-digit",
                  })}
                  {s.direction
                    ? ` · ${s.direction === "entry" ? "Check-in" : "Check-out"}`
                    : ""}
                </span>
                <span className="text-muted-foreground text-xs tabular-nums">
                  score {Number(s.id_confidence).toFixed(2)}
                </span>
              </div>
              <p className="text-muted-foreground text-xs">
                {s.camera_id} ·{" "}
                {s.applied
                  ? "applied"
                  : (SIGHTING_NOTE[s.note ?? ""] ?? s.note ?? "not applied")}
              </p>
            </li>
          ))}
        </ol>
      </SheetContent>
    </Sheet>
  );
}
