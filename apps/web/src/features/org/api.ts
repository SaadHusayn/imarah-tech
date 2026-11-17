import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { refreshSession } from "@/lib/auth/session";

export type Org = components["schemas"]["OrgOut"];
export type OrgUpdate = components["schemas"]["OrgUpdate"];

export const orgKeys = { all: ["org"] as const };

export function useOrg() {
  return useQuery({
    queryKey: orgKeys.all,
    queryFn: async () => unwrap(await api.GET("/api/v1/org")),
  });
}

export function useUpdateOrg() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: OrgUpdate) => unwrap(await api.PATCH("/api/v1/org", { body })),
    onSuccess: (org) => {
      qc.setQueryData(orgKeys.all, org);
      void refreshSession(); // refresh /me org summary (name in header)
    },
  });
}

export function useUploadLogo() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) =>
      unwrap(
        await api.POST("/api/v1/org/logo", {
          body: { file: file as unknown as string },
          bodySerializer: () => {
            const fd = new FormData();
            fd.append("file", file);
            return fd;
          },
        }),
      ),
    onSuccess: (org) => {
      qc.setQueryData(orgKeys.all, org);
      void refreshSession();
    },
  });
}
