import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Dashboard = S["Dashboard"];
export type Tile = S["Tile"];
export type ProjectCard = S["ProjectCard"];
export type DayCounts = S["DayCounts"];
export type ProgressPoint = S["ProgressPoint"];
export type CostBreakdown = S["CostBreakdown"];
export type ProjectOverview = S["ProjectOverview"];
export type CountRow = S["CountRow"];
export type AttendanceReport = S["AttendanceReport"];
export type LedgerReport = S["LedgerReport"];
export type MaterialsReport = S["MaterialsReport"];
export type ProgressReport = S["ProgressReport"];
export type SafetyReport = S["SafetyReport"];
export type InsuranceReport = S["InsuranceReport"];
export type ProjectSummary = S["ProjectSummary"];
export type RunDetail = S["RunDetail"];

export function useDashboard() {
  return useQuery({
    queryKey: ["dashboard"],
    queryFn: async () => unwrap(await api.GET("/api/v1/dashboard")),
    refetchInterval: 60_000,
  });
}

export function useProjectOverview(projectId: string) {
  return useQuery({
    queryKey: ["overview", projectId],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/overview", {
          params: { path: { project_id: projectId } },
        }),
      ),
  });
}

type Range = { project_id: string; from: string; to: string };

export function useAttendanceReport(q: Range & { contractor_id?: string }, enabled: boolean) {
  return useQuery({
    queryKey: ["report", "attendance", q],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/reports/attendance", { params: { query: q } })),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useLedgerReport(q: { project_id?: string; contractor_id?: string }, enabled: boolean) {
  return useQuery({
    queryKey: ["report", "ledger", q],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/reports/contractor-ledger", { params: { query: q } })),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useMaterialsReport(q: Range, enabled: boolean) {
  return useQuery({
    queryKey: ["report", "materials", q],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/reports/materials", { params: { query: q } })),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useProgressReport(q: Range, enabled: boolean) {
  return useQuery({
    queryKey: ["report", "progress", q],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/reports/progress", { params: { query: q } })),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useSafetyReport(q: Range, enabled: boolean) {
  return useQuery({
    queryKey: ["report", "safety", q],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/reports/safety", { params: { query: q } })),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useInsuranceReport(
  q: { project_id?: string; status?: S["PolicyStatus"] },
  enabled: boolean,
) {
  return useQuery({
    queryKey: ["report", "insurance", q],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/reports/insurance", { params: { query: q } })),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useProjectSummary(projectId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["report", "summary", projectId],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/reports/project-summary/{project_id}", {
          params: { path: { project_id: projectId } },
        }),
      ),
    enabled,
  });
}

export function usePayrollReport(runId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["report", "payroll", runId],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/reports/payroll/{run_id}", {
          params: { path: { run_id: runId } },
        }),
      ),
    enabled,
  });
}

/** Build a download URL for a report in CSV/PDF form. */
export function reportUrl(path: string, query: Record<string, string | undefined>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) if (v) qs.set(k, v);
  return `/api/v1/reports/${path}?${qs.toString()}`;
}
