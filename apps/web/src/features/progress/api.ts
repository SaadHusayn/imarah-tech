import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type ProjectProgress = S["ProjectProgress"];
export type ProgressOut = S["ProgressOut"];
export type ProgressCreate = S["ProgressCreate"];
export type Dpr = S["DprOut"];
export type DprSave = S["DprSave"];
export type DprListItem = S["DprListItem"];
export type IssueIn = S["IssueIn"];

const upload = (file: File, extra?: Record<string, string>) => ({
  body: { file: file as unknown as string, ...(extra ?? {}) },
  bodySerializer: () => {
    const fd = new FormData();
    fd.append("file", file);
    for (const [k, v] of Object.entries(extra ?? {})) fd.append(k, v);
    return fd;
  },
});

export function useProgress(projectId: string) {
  return useQuery({
    queryKey: ["progress", projectId],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/progress", {
          params: { path: { project_id: projectId } },
        }),
      ),
  });
}

export function useTaskHistory(taskId: string | null) {
  return useQuery({
    queryKey: ["progress", "task", taskId],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/tasks/{task_id}/progress-updates", {
          params: { path: { task_id: taskId! } },
        }),
      ),
    enabled: !!taskId,
  });
}

export function useAddProgress(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({
      taskId,
      body,
      photo,
    }: {
      taskId: string;
      body: ProgressCreate;
      photo?: File | null;
    }) => {
      const res = unwrap(
        await api.POST("/api/v1/tasks/{task_id}/progress-updates", {
          params: { path: { task_id: taskId } },
          body,
        }),
      );
      if (photo) {
        unwrap(
          await api.POST("/api/v1/progress-updates/{update_id}/photos", {
            params: { path: { update_id: res.update.id } },
            ...upload(photo),
          }),
        );
      }
      return res;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["progress"] });
      void qc.invalidateQueries({ queryKey: ["projects", projectId] });
      void qc.invalidateQueries({ queryKey: ["dpr", projectId] });
    },
  });
}

export function useDprList(projectId: string) {
  return useQuery({
    queryKey: ["dpr", projectId, "list"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/daily-reports", {
          params: { path: { project_id: projectId } },
        }),
      ),
  });
}

export function useDpr(projectId: string, day: string) {
  return useQuery({
    queryKey: ["dpr", projectId, day],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/daily-reports/{day}", {
          params: { path: { project_id: projectId, day } },
        }),
      ),
  });
}

function useDprMutation<V>(
  projectId: string,
  day: string,
  fn: (v: V) => Promise<Dpr>,
) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (d) => {
      qc.setQueryData(["dpr", projectId, day], d);
      void qc.invalidateQueries({ queryKey: ["dpr", projectId, "list"] });
    },
  });
}

export const useSaveDpr = (projectId: string, day: string) =>
  useDprMutation(projectId, day, async (body: DprSave) =>
    unwrap(
      await api.PUT("/api/v1/projects/{project_id}/daily-reports/{day}", {
        params: { path: { project_id: projectId, day } },
        body,
      }),
    ),
  );
export const useSubmitDpr = (projectId: string, day: string) =>
  useDprMutation(projectId, day, async (id: string) =>
    unwrap(
      await api.POST("/api/v1/daily-reports/{dpr_id}/submit", {
        params: { path: { dpr_id: id } },
      }),
    ),
  );
export const useReopenDpr = (projectId: string, day: string) =>
  useDprMutation(
    projectId,
    day,
    async ({ id, reason }: { id: string; reason: string }) =>
      unwrap(
        await api.POST("/api/v1/daily-reports/{dpr_id}/reopen", {
          params: { path: { dpr_id: id } },
          body: { reason },
        }),
      ),
  );
export const useDprPhoto = (projectId: string, day: string) =>
  useDprMutation(
    projectId,
    day,
    async ({
      id,
      file,
      caption,
    }: {
      id: string;
      file: File;
      caption?: string;
    }) =>
      unwrap(
        await api.POST("/api/v1/daily-reports/{dpr_id}/photos", {
          params: { path: { dpr_id: id } },
          ...upload(file, caption ? { caption } : undefined),
        }),
      ),
  );
