import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Violation = S["ViolationOut"];
export type ViolationCreate = S["ViolationCreate"];
export type ViolationUpdate = S["ViolationUpdate"];
export type Incident = S["IncidentOut"];
export type IncidentCreate = S["IncidentCreate"];
export type IncidentUpdate = S["IncidentUpdate"];
export type SafetySummary = S["SafetySummary"];

export type ViolationFilters = {
  status?: Violation["status"];
  anonymous?: boolean;
};

export function useViolations(projectId: string, f: ViolationFilters = {}) {
  return useQuery({
    queryKey: ["safety", projectId, "violations", f],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/violations", {
          params: {
            path: { project_id: projectId },
            query: { status: f.status, anonymous: f.anonymous },
          },
        }),
      ),
  });
}

export function useWorkerViolations(workerId: string, enabled = true) {
  return useQuery({
    queryKey: ["safety", "worker", workerId],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/workers/{worker_id}/violations", {
          params: { path: { worker_id: workerId } },
        }),
      ),
    enabled,
  });
}

export function useSafetySummary(projectId: string) {
  return useQuery({
    queryKey: ["safety", projectId, "summary"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/safety-summary", {
          params: { path: { project_id: projectId } },
        }),
      ),
  });
}

export function useIncidents(projectId: string) {
  return useQuery({
    queryKey: ["safety", projectId, "incidents"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/incidents", {
          params: { path: { project_id: projectId } },
        }),
      ),
  });
}

function useInvalidate(projectId: string) {
  const qc = useQueryClient();
  return () =>
    qc.invalidateQueries({
      queryKey: ["safety"],
      predicate: (q) =>
        q.queryKey.includes(projectId) || q.queryKey[1] === "worker",
    });
}

const photoBody = (file: File) => ({
  body: { file: file as unknown as string },
  bodySerializer: () => {
    const fd = new FormData();
    fd.append("file", file);
    return fd;
  },
});

export function useCreateViolation(projectId: string) {
  const invalidate = useInvalidate(projectId);
  return useMutation({
    mutationFn: async ({
      body,
      photo,
    }: {
      body: ViolationCreate;
      photo?: File | null;
    }) => {
      const v = unwrap(
        await api.POST("/api/v1/projects/{project_id}/violations", {
          params: { path: { project_id: projectId } },
          body,
        }),
      );
      if (photo)
        return unwrap(
          await api.POST("/api/v1/violations/{violation_id}/snapshot", {
            params: { path: { violation_id: v.id } },
            ...photoBody(photo),
          }),
        );
      return v;
    },
    onSuccess: invalidate,
  });
}

export function useUpdateViolation(projectId: string) {
  const invalidate = useInvalidate(projectId);
  return useMutation({
    mutationFn: async ({ id, body }: { id: string; body: ViolationUpdate }) =>
      unwrap(
        await api.PATCH("/api/v1/violations/{violation_id}", {
          params: { path: { violation_id: id } },
          body,
        }),
      ),
    onSuccess: invalidate,
  });
}

export function useSaveIncident(projectId: string) {
  const invalidate = useInvalidate(projectId);
  return useMutation({
    mutationFn: async ({
      id,
      body,
      photo,
    }: {
      id?: string;
      body: IncidentCreate | IncidentUpdate;
      photo?: File | null;
    }) => {
      const inc = id
        ? unwrap(
            await api.PATCH("/api/v1/incidents/{incident_id}", {
              params: { path: { incident_id: id } },
              body: body as IncidentUpdate,
            }),
          )
        : unwrap(
            await api.POST("/api/v1/projects/{project_id}/incidents", {
              params: { path: { project_id: projectId } },
              body: body as IncidentCreate,
            }),
          );
      if (photo)
        return unwrap(
          await api.POST("/api/v1/incidents/{incident_id}/photos", {
            params: { path: { incident_id: inc.id } },
            ...photoBody(photo),
          }),
        );
      return inc;
    },
    onSuccess: invalidate,
  });
}
