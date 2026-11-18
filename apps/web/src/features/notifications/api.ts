import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

export type Notification = components["schemas"]["NotificationOut"];

const keys = {
  all: ["notifications"] as const,
  count: ["notifications", "count"] as const,
  list: (f: object) => ["notifications", "list", f] as const,
};

export function useUnreadCount() {
  return useQuery({
    queryKey: keys.count,
    queryFn: async () => unwrap(await api.GET("/api/v1/notifications/unread-count")),
    refetchInterval: 60_000, // NTF-01: poll every 60 s
    refetchIntervalInBackground: false,
  });
}

export function useNotifications(f: { unread?: boolean; page?: number; pageSize?: number }, enabled = true) {
  return useQuery({
    queryKey: keys.list(f),
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/notifications", {
          params: { query: { unread: f.unread ?? false, page: f.page ?? 1, page_size: f.pageSize ?? 25 } },
        }),
      ),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useMarkRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) =>
      unwrap(await api.POST("/api/v1/notifications/{notification_id}/read", { params: { path: { notification_id: id } } })),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: keys.all });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useMarkAllRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => unwrap(await api.POST("/api/v1/notifications/read-all")),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: keys.all });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}
