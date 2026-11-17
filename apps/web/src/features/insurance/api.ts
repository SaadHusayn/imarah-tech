import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Policy = S["PolicyOut"];
export type PolicyCreate = S["PolicyCreate"];
export type PolicyUpdate = S["PolicyUpdate"];
export type PolicyStatus = Policy["status"];
export type WorkerBrief = S["WorkerBrief"];

export type PolicyFilters = {
  page?: number;
  scope?: Policy["scope"];
  project_id?: string;
  worker_id?: string;
  status?: PolicyStatus;
};

export function usePolicies(f: PolicyFilters, enabled = true) {
  return useQuery({
    queryKey: ["insurance", "list", f],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/insurance-policies", {
          params: { query: { page: f.page ?? 1, page_size: 50, scope: f.scope, project_id: f.project_id, worker_id: f.worker_id, status: f.status } },
        }),
      ),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useSavePolicy() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, body }: { id?: string; body: PolicyCreate | PolicyUpdate }) =>
      id
        ? unwrap(await api.PATCH("/api/v1/insurance-policies/{policy_id}", { params: { path: { policy_id: id } }, body }))
        : unwrap(await api.POST("/api/v1/insurance-policies", { body: body as PolicyCreate })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["insurance"] }),
  });
}

export function useArchivePolicy() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) =>
      unwrap(await api.DELETE("/api/v1/insurance-policies/{policy_id}", { params: { path: { policy_id: id } } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["insurance"] }),
  });
}

export function useUploadPolicyDoc() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, file }: { id: string; file: File }) =>
      unwrap(
        await api.POST("/api/v1/insurance-policies/{policy_id}/document", {
          params: { path: { policy_id: id } },
          body: { file: file as unknown as string },
          bodySerializer: () => {
            const fd = new FormData();
            fd.append("file", file);
            return fd;
          },
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["insurance"] }),
  });
}

export function useCoveredWorkers(policyId: string | null) {
  return useQuery({
    queryKey: ["insurance", "covered", policyId],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/insurance-policies/{policy_id}/workers", { params: { path: { policy_id: policyId! } } })),
    enabled: !!policyId,
  });
}

export function useSetCoveredWorkers(policyId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (worker_ids: string[]) =>
      unwrap(await api.PUT("/api/v1/insurance-policies/{policy_id}/workers", { params: { path: { policy_id: policyId } }, body: { worker_ids } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["insurance"] }),
  });
}

export function useUninsured(projectId: string, enabled = true) {
  return useQuery({
    queryKey: ["insurance", "uninsured", projectId],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/projects/{project_id}/uninsured-workers", { params: { path: { project_id: projectId } } })),
    enabled,
  });
}

export async function openFile(fileId: string) {
  const res = unwrap(await api.GET("/api/v1/files/{file_id}/url", { params: { path: { file_id: fileId } } }));
  window.open(res.url, "_blank", "noopener");
}
