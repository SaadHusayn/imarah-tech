import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Project = S["ProjectOut"];
export type ProjectCreate = S["ProjectCreate"];
export type ProjectUpdate = S["ProjectUpdate"];
export type ProjectStatus = Project["status"];
export type Milestone = S["MilestoneOut"];
export type MilestoneCreate = S["MilestoneCreate"];
export type MilestoneUpdate = S["MilestoneUpdate"];
export type Task = S["TaskOut"];
export type TaskCreate = S["TaskCreate"];
export type TaskUpdate = S["TaskUpdate"];
export type Member = S["MemberOut"];
export type PpeItem = S["PpeRequirements"]["items"][number];

export const projectKeys = {
  all: ["projects"] as const,
  list: (f: object) => ["projects", "list", f] as const,
  detail: (id: string) => ["projects", id] as const,
  milestones: (id: string) => ["projects", id, "milestones"] as const,
  tasks: (id: string) => ["projects", id, "tasks"] as const,
  members: (id: string) => ["projects", id, "members"] as const,
  ppe: (id: string) => ["projects", id, "ppe"] as const,
};

const path = (project_id: string) => ({ params: { path: { project_id } } });

export function useProjects(f: { page?: number; q?: string; status?: ProjectStatus; pageSize?: number } = {}) {
  return useQuery({
    queryKey: projectKeys.list(f),
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects", {
          params: { query: { page: f.page ?? 1, page_size: f.pageSize ?? 25, q: f.q || undefined, status: f.status } },
        }),
      ),
    placeholderData: keepPreviousData,
  });
}

/** Small helper for pickers: every project the user can see (up to 100). */
export function useProjectOptions() {
  return useProjects({ pageSize: 100 });
}

export function useProject(id: string) {
  return useQuery({
    queryKey: projectKeys.detail(id),
    queryFn: async () => unwrap(await api.GET("/api/v1/projects/{project_id}", path(id))),
  });
}

export function useCreateProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: ProjectCreate) => unwrap(await api.POST("/api/v1/projects", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: projectKeys.all }),
  });
}

export function useUpdateProject(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: ProjectUpdate) =>
      unwrap(await api.PATCH("/api/v1/projects/{project_id}", { ...path(id), body })),
    onSuccess: (p) => {
      qc.setQueryData(projectKeys.detail(id), p);
      void qc.invalidateQueries({ queryKey: ["projects", "list"] });
    },
  });
}

export function useArchiveProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => unwrap(await api.DELETE("/api/v1/projects/{project_id}", path(id))),
    onSuccess: () => qc.invalidateQueries({ queryKey: projectKeys.all }),
  });
}

// ---- members / PPE ---------------------------------------------------------
export function useMembers(id: string, enabled = true) {
  return useQuery({
    queryKey: projectKeys.members(id),
    queryFn: async () => unwrap(await api.GET("/api/v1/projects/{project_id}/members", path(id))),
    enabled,
  });
}

export function useSetMembers(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (user_ids: string[]) =>
      unwrap(await api.PUT("/api/v1/projects/{project_id}/members", { ...path(id), body: { user_ids } })),
    onSuccess: (m) => qc.setQueryData(projectKeys.members(id), m),
  });
}

export function usePpe(id: string) {
  return useQuery({
    queryKey: projectKeys.ppe(id),
    queryFn: async () => unwrap(await api.GET("/api/v1/projects/{project_id}/ppe-requirements", path(id))),
  });
}

export function useSetPpe(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (items: PpeItem[]) =>
      unwrap(await api.PUT("/api/v1/projects/{project_id}/ppe-requirements", { ...path(id), body: { items } })),
    onSuccess: (r) => qc.setQueryData(projectKeys.ppe(id), r),
  });
}

// ---- milestones & tasks ------------------------------------------------------
export function useMilestones(id: string) {
  return useQuery({
    queryKey: projectKeys.milestones(id),
    queryFn: async () => unwrap(await api.GET("/api/v1/projects/{project_id}/milestones", path(id))),
  });
}

export function useTasks(id: string) {
  return useQuery({
    queryKey: projectKeys.tasks(id),
    queryFn: async () => unwrap(await api.GET("/api/v1/projects/{project_id}/tasks", path(id))),
  });
}

function usePlanInvalidate(projectId: string) {
  const qc = useQueryClient();
  return () => {
    void qc.invalidateQueries({ queryKey: projectKeys.milestones(projectId) });
    void qc.invalidateQueries({ queryKey: projectKeys.tasks(projectId) });
  };
}

export function useSaveMilestone(projectId: string) {
  const invalidate = usePlanInvalidate(projectId);
  return useMutation({
    mutationFn: async ({ id, body }: { id?: string; body: MilestoneCreate | MilestoneUpdate }) =>
      id
        ? unwrap(await api.PATCH("/api/v1/milestones/{milestone_id}", { params: { path: { milestone_id: id } }, body }))
        : unwrap(await api.POST("/api/v1/projects/{project_id}/milestones", { ...path(projectId), body: body as MilestoneCreate })),
    onSuccess: invalidate,
  });
}

export function useArchiveMilestone(projectId: string) {
  const invalidate = usePlanInvalidate(projectId);
  return useMutation({
    mutationFn: async (id: string) =>
      unwrap(await api.DELETE("/api/v1/milestones/{milestone_id}", { params: { path: { milestone_id: id } } })),
    onSuccess: invalidate,
  });
}

export function useSaveTask(projectId: string) {
  const invalidate = usePlanInvalidate(projectId);
  return useMutation({
    mutationFn: async ({ id, body }: { id?: string; body: TaskCreate | TaskUpdate }) =>
      id
        ? unwrap(await api.PATCH("/api/v1/tasks/{task_id}", { params: { path: { task_id: id } }, body }))
        : unwrap(await api.POST("/api/v1/projects/{project_id}/tasks", { ...path(projectId), body: body as TaskCreate })),
    onSuccess: invalidate,
  });
}

export function useArchiveTask(projectId: string) {
  const invalidate = usePlanInvalidate(projectId);
  return useMutation({
    mutationFn: async (id: string) =>
      unwrap(await api.DELETE("/api/v1/tasks/{task_id}", { params: { path: { task_id: id } } })),
    onSuccess: invalidate,
  });
}
