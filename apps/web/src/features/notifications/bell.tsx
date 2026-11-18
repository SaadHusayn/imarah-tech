"use client";

import { Bell, CheckCheck } from "lucide-react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useMarkAllRead, useMarkRead, useNotifications, useUnreadCount } from "@/features/notifications/api";
import { NOTIFICATION_ICON } from "@/features/reports/dashboard-ui";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

/** Top-bar bell: unread count polled every 60 s, latest items in a dropdown (NTF-01). */
export function NotificationBell() {
  const router = useRouter();
  const count = useUnreadCount().data?.unread ?? 0;
  const list = useNotifications({ pageSize: 8 });
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();

  return (
    <DropdownMenu onOpenChange={(o) => o && list.refetch()}>
      <DropdownMenuTrigger
        render={
          <Button
            variant="ghost"
            size="icon"
            className="relative"
            aria-label={count ? `Notifications, ${count} unread` : "Notifications"}
          />
        }
      >
        <Bell />
        {count ? (
          <span className="bg-destructive absolute top-1 right-1 flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[10px] leading-none font-semibold text-white tabular-nums">
            {count > 99 ? "99+" : count}
          </span>
        ) : null}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80 max-w-[calc(100vw-2rem)]">
        <div className="flex items-center justify-between px-2 py-1.5">
          <p className="text-sm font-medium">Notifications</p>
          {count ? (
            <Button variant="ghost" size="xs" onClick={() => markAll.mutate()} disabled={markAll.isPending}>
              <CheckCheck /> Mark all read
            </Button>
          ) : null}
        </div>
        <DropdownMenuSeparator />
        {list.data?.items.length ? (
          list.data.items.map((n) => {
            const Icon = NOTIFICATION_ICON[n.type] ?? Bell;
            return (
              <DropdownMenuItem
                key={n.id}
                className="items-start gap-2.5 py-2"
                onClick={() => {
                  if (!n.read_at) markRead.mutate(n.id);
                  if (n.link) router.push(n.link);
                }}
              >
                <Icon className="mt-0.5 shrink-0" />
                <div className="min-w-0 flex-1">
                  <p className={cn("text-sm leading-snug whitespace-normal", !n.read_at && "font-medium")}>{n.title}</p>
                  <p className="text-muted-foreground text-xs">{formatDateTime(n.created_at)}</p>
                </div>
                {!n.read_at ? <span className="bg-primary mt-1.5 size-2 shrink-0 rounded-full" /> : null}
              </DropdownMenuItem>
            );
          })
        ) : (
          <p className="text-muted-foreground px-2 py-6 text-center text-sm">No notifications yet.</p>
        )}
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={() => router.push("/notifications")} className="justify-center text-sm">
          See all
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
