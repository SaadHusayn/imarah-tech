"use client";

import {
  AlertTriangle,
  Banknote,
  Bell,
  Boxes,
  Building,
  CameraOff,
  ClipboardX,
  Clock,
  HardHat,
  PackageCheck,
  ShieldAlert,
  ShieldX,
  TrendingUp,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";

import { Card, CardContent } from "@/components/ui/card";
import type { Notification } from "@/features/notifications/api";
import type { Tile } from "@/features/reports/api";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

const TILE_ICON: Record<string, LucideIcon> = {
  projects: Building,
  progress: TrendingUp,
  present: HardHat,
  violations: ShieldAlert,
  low_stock: Boxes,
  cost: Wallet,
  workers: Users,
  balance: Banknote,
};

const TONE: Record<Tile["tone"] & string, string> = {
  default: "",
  good: "text-emerald-700 dark:text-emerald-400",
  warn: "text-amber-700 dark:text-amber-400",
  bad: "text-destructive",
};

export function StatTile({ tile }: { tile: Tile }) {
  const Icon = TILE_ICON[tile.key] ?? AlertTriangle;
  const body = (
    <Card size="sm" className={cn("h-full", tile.href && "group-hover:ring-ring/40 transition-shadow")}>
      <CardContent className="flex items-start gap-3">
        <div className="bg-muted rounded-lg p-2">
          <Icon className="text-muted-foreground size-5" />
        </div>
        <div className="min-w-0">
          <p className="text-muted-foreground text-xs">{tile.label}</p>
          <p className="text-2xl font-semibold tabular-nums">{tile.value}</p>
          {tile.hint ? <p className={cn("text-xs", TONE[tile.tone ?? "default"] || "text-muted-foreground")}>{tile.hint}</p> : null}
        </div>
      </CardContent>
    </Card>
  );
  return tile.href ? (
    <Link href={tile.href} className="group">
      {body}
    </Link>
  ) : (
    body
  );
}

export function TileGrid({ tiles }: { tiles: Tile[] }) {
  return (
    <div className={cn("grid grid-cols-2 gap-3", tiles.length >= 5 ? "lg:grid-cols-5" : "lg:grid-cols-4")}>
      {tiles.map((t) => (
        <StatTile key={t.key} tile={t} />
      ))}
    </div>
  );
}

export const NOTIFICATION_ICON: Record<Notification["type"], LucideIcon> = {
  insurance_expiring: ShieldAlert,
  insurance_expired: ShieldX,
  low_stock: Boxes,
  new_violation: AlertTriangle,
  overdue_task: Clock,
  missing_dpr: ClipboardX,
  camera_offline: CameraOff,
  material_suggestion: PackageCheck,
};

export function NotificationRow({
  n,
  onOpen,
  compact,
}: {
  n: Notification;
  onOpen?: (n: Notification) => void;
  compact?: boolean;
}) {
  const Icon = NOTIFICATION_ICON[n.type] ?? Bell;
  const inner = (
    <div className={cn("flex items-start gap-3 rounded-md px-2 py-2", n.link && "hover:bg-muted/60")}>
      <Icon
        className={cn(
          "mt-0.5 size-4 shrink-0",
          n.type === "new_violation" || n.type === "insurance_expired" ? "text-destructive" : "text-muted-foreground",
        )}
      />
      <div className="min-w-0 flex-1">
        <p className={cn("text-sm", !n.read_at && "font-medium")}>{n.title}</p>
        {n.body && !compact ? <p className="text-muted-foreground text-xs">{n.body}</p> : null}
        <p className="text-muted-foreground text-xs">{formatDateTime(n.created_at)}</p>
      </div>
      {!n.read_at ? <span className="bg-primary mt-1.5 size-2 shrink-0 rounded-full" aria-label="Unread" /> : null}
    </div>
  );
  return n.link ? (
    <Link href={n.link} onClick={() => onOpen?.(n)} className="block">
      {inner}
    </Link>
  ) : (
    <button type="button" className="block w-full text-left" onClick={() => onOpen?.(n)}>
      {inner}
    </button>
  );
}
