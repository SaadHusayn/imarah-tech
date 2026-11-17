import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Worker = S["WorkerOut"];
export type WorkerLimited = S["WorkerLimitedOut"];
export type WorkerCreate = S["WorkerCreate"];
export type WorkerUpdate = S["WorkerUpdate"];
export type WageRate = S["WageRateOut"];
export type WageRateCreate = S["WageRateCreate"];
export type Assignment = S["AssignmentOut"];
export type Trade = Worker["trade"];
export type WorkerStatus = Worker["status"];

export function isFull(w: Worker | WorkerLimited): w is Worker {
  return "cnic" in w;
}

export type WorkerFilters = {
  page: number;
  q?: string;
  project_id?: string;
  contractor_id?: string;
  direct_only?: boolean;
  trade?: Trade;
  status?: WorkerStatus;
};

export const workerKeys = {
  all: ["workers"] as const,
  list: (f: WorkerFilters) => ["workers", "list", f] as const,
  detail: (id: string) => ["workers", id] as const,
  wages: (id: string) => ["workers", id, "wages"] as const,
  assignments: (id: string) => ["workers", id, "assignments"] as const,
};

const wpath = (worker_id: string) => ({ params: { path: { worker_id } } });

export function useWorkers(f: WorkerFilters) {
  return useQuery({
    queryKey: workerKeys.list(f),
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/workers", {
          params: {
            query: {
              page: f.page,
              page_size: 25,
              q: f.q || undefined,
              project_id: f.project_id,
              contractor_id: f.contractor_id,
              direct_only: f.direct_only || undefined,
              trade: f.trade,
              status: f.status,
            },
          },
        }),
      ),
    placeholderData: keepPreviousData,
  });
}

export function useWorker(id: string) {
  return useQuery({
    queryKey: workerKeys.detail(id),
    queryFn: async () => unwrap(await api.GET("/api/v1/workers/{worker_id}", wpath(id))),
  });
}

export function useCreateWorker() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: WorkerCreate) => unwrap(await api.POST("/api/v1/workers", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: workerKeys.all }),
  });
}

export function useUpdateWorker(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: WorkerUpdate) => unwrap(await api.PATCH("/api/v1/workers/{worker_id}", { ...wpath(id), body })),
    onSuccess: (w) => {
      qc.setQueryData(workerKeys.detail(id), w);
      void qc.invalidateQueries({ queryKey: ["workers", "list"] });
    },
  });
}

export function useArchiveWorker() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => unwrap(await api.DELETE("/api/v1/workers/{worker_id}", wpath(id))),
    onSuccess: () => qc.invalidateQueries({ queryKey: workerKeys.all }),
  });
}

export function useUploadWorkerPhoto(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) =>
      unwrap(
        await api.POST("/api/v1/workers/{worker_id}/photo", {
          ...wpath(id),
          body: { file: file as unknown as string },
          bodySerializer: () => {
            const fd = new FormData();
            fd.append("file", file);
            return fd;
          },
        }),
      ),
    onSuccess: (w) => qc.setQueryData(workerKeys.detail(id), w),
  });
}

export function useWageRates(id: string, enabled = true) {
  return useQuery({
    queryKey: workerKeys.wages(id),
    queryFn: async () => unwrap(await api.GET("/api/v1/workers/{worker_id}/wage-rates", wpath(id))),
    enabled,
  });
}

export function useAddWageRate(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: WageRateCreate) =>
      unwrap(await api.POST("/api/v1/workers/{worker_id}/wage-rates", { ...wpath(id), body })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: workerKeys.wages(id) });
      void qc.invalidateQueries({ queryKey: workerKeys.detail(id) });
    },
  });
}

export function useAssignments(id: string) {
  return useQuery({
    queryKey: workerKeys.assignments(id),
    queryFn: async () => unwrap(await api.GET("/api/v1/workers/{worker_id}/assignments", wpath(id))),
  });
}

export function useAssign(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: { project_id: string; start_date: string; end_date?: string | null }) =>
      unwrap(await api.POST("/api/v1/workers/{worker_id}/assignments", { ...wpath(id), body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: workerKeys.all }),
  });
}

export function useEndAssignment(workerId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ assignmentId, end_date }: { assignmentId: string; end_date: string | null }) =>
      unwrap(
        await api.PATCH("/api/v1/assignments/{assignment_id}", {
          params: { path: { assignment_id: assignmentId } },
          body: { end_date },
        }),
      ),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: workerKeys.assignments(workerId) });
      void qc.invalidateQueries({ queryKey: workerKeys.all });
    },
  });
}
