"use client";

import { Bell, CheckCheck } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/empty-state";
import { PageHeader } from "@/components/page-header";
import { PageSpinner } from "@/components/route-params";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useMarkAllRead, useMarkRead, useNotifications, useUnreadCount } from "@/features/notifications/api";
import { NotificationRow } from "@/features/reports/dashboard-ui";
import { cn } from "@/lib/utils";

export default function NotificationsPage() {
  const [unread, setUnread] = useState(false);
  const [page, setPage] = useState(1);
  const { data, isLoading } = useNotifications({ unread, page, pageSize: 25 });
  const count = useUnreadCount().data?.unread ?? 0;
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <>
      <PageHeader
        title="Notifications"
        description="Insurance expiry, low stock, safety violations, overdue tasks, missing daily reports and offline stations."
        actions={
          <Button variant="outline" disabled={!count || markAll.isPending} onClick={() => markAll.mutate()}>
            <CheckCheck /> Mark all read
          </Button>
        }
      />
      <div className="mb-3 flex gap-1">
        {[
          { v: false, label: "All" },
          { v: true, label: `Unread${count ? ` (${count})` : ""}` },
        ].map((f) => (
          <Button
            key={f.label}
            size="sm"
            variant={unread === f.v ? "secondary" : "ghost"}
            className={cn(unread === f.v && "font-medium")}
            onClick={() => {
              setUnread(f.v);
              setPage(1);
            }}
          >
            {f.label}
          </Button>
        ))}
      </div>
      {isLoading ? (
        <PageSpinner />
      ) : !data?.items.length ? (
        <EmptyState icon={Bell} title={unread ? "All caught up" : "No notifications yet"} description="Scans run every 15 minutes." />
      ) : (
        <Card>
          <CardContent className="grid gap-0.5">
            {data.items.map((n) => (
              <NotificationRow key={n.id} n={n} onOpen={(x) => !x.read_at && markRead.mutate(x.id)} />
            ))}
          </CardContent>
        </Card>
      )}
      {pages > 1 ? (
        <div className="mt-3 flex items-center justify-end gap-2 text-sm">
          <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-muted-foreground tabular-nums">
            {page} / {pages}
          </span>
          <Button size="sm" variant="outline" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </div>
      ) : null}
    </>
  );
}
