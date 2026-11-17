import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Run = S["RunOut"];
export type RunDetail = S["RunDetail"];
export type Line = S["LineOut"];
export type ItemCreate = S["ItemCreate"];
export type MarkPaid = S["MarkPaid"];
export type Advance = S["AdvanceOut"];
export type AdvanceCreate = S["AdvanceCreate"];

export const payrollKeys = {
  runs: (projectId: string) => ["payroll", "runs", projectId] as const,
  run: (runId: string) => ["payroll", "run", runId] as const,
  advances: (workerId: string) => ["payroll", "advances", workerId] as const,
};

export function useRuns(projectId: string) {
  return useQuery({
    queryKey: payrollKeys.runs(projectId),
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/projects/{project_id}/payroll-runs", { params: { path: { project_id: projectId } } })),
  });
}

export function useRun(runId: string) {
  return useQuery({
    queryKey: payrollKeys.run(runId),
    queryFn: async () => unwrap(await api.GET("/api/v1/payroll-runs/{run_id}", { params: { path: { run_id: runId } } })),
  });
}

export function useCreateRun(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: { period_date: string; notes?: string | null }) =>
      unwrap(await api.POST("/api/v1/projects/{project_id}/payroll-runs", { params: { path: { project_id: projectId } }, body })),
    onSuccess: (run) => {
      qc.setQueryData(payrollKeys.run(run.id), run);
      void qc.invalidateQueries({ queryKey: payrollKeys.runs(projectId) });
    },
  });
}

/** All run commands return the updated run detail; keep the cache in sync. */
function useRunCommand<V>(runId: string, fn: (v: V) => Promise<RunDetail>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (run) => {
      qc.setQueryData(payrollKeys.run(runId), run);
      void qc.invalidateQueries({ queryKey: payrollKeys.runs(run.project_id) });
      void qc.invalidateQueries({ queryKey: ["attendance", run.project_id] });
    },
  });
}

const rp = (run_id: string) => ({ params: { path: { run_id } } });

export const useRegenerate = (runId: string) =>
  useRunCommand(runId, async () => unwrap(await api.POST("/api/v1/payroll-runs/{run_id}/regenerate", rp(runId))));
export const useSubmitReview = (runId: string) =>
  useRunCommand(runId, async () => unwrap(await api.POST("/api/v1/payroll-runs/{run_id}/submit-review", rp(runId))));
export const useFinalize = (runId: string) =>
  useRunCommand(runId, async () => unwrap(await api.POST("/api/v1/payroll-runs/{run_id}/finalize", rp(runId))));
export const useAddItem = (runId: string) =>
  useRunCommand(runId, async ({ lineId, body }: { lineId: string; body: ItemCreate }) =>
    unwrap(await api.POST("/api/v1/payroll-lines/{line_id}/items", { params: { path: { line_id: lineId } }, body })),
  );
export const useDeleteItem = (runId: string) =>
  useRunCommand(runId, async (itemId: string) =>
    unwrap(await api.DELETE("/api/v1/payroll-line-items/{item_id}", { params: { path: { item_id: itemId } } })),
  );
export const useMarkPaid = (runId: string) =>
  useRunCommand(runId, async ({ lineId, body }: { lineId: string; body: MarkPaid }) =>
    unwrap(await api.POST("/api/v1/payroll-lines/{line_id}/mark-paid", { params: { path: { line_id: lineId } }, body })),
  );

export function useDeleteRun(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (runId: string) => unwrap(await api.DELETE("/api/v1/payroll-runs/{run_id}", rp(runId))),
    onSuccess: () => qc.invalidateQueries({ queryKey: payrollKeys.runs(projectId) }),
  });
}

export function useAdvances(workerId: string, enabled = true) {
  return useQuery({
    queryKey: payrollKeys.advances(workerId),
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/workers/{worker_id}/advances", { params: { path: { worker_id: workerId } } })),
    enabled,
    retry: false,
  });
}

export function useCreateAdvance(workerId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: AdvanceCreate) =>
      unwrap(await api.POST("/api/v1/workers/{worker_id}/advances", { params: { path: { worker_id: workerId } }, body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: payrollKeys.advances(workerId) }),
  });
}
