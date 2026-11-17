import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Sheet = S["Sheet"];
export type SheetRow = S["SheetRow"];
export type RecordIn = S["RecordIn"];
export type AttendanceStatus = RecordIn["status"];

export const attendanceKeys = {
  sheet: (projectId: string, day: string) => ["attendance", projectId, day] as const,
  project: (projectId: string) => ["attendance", projectId] as const,
};

export function useSheet(projectId: string, day: string) {
  return useQuery({
    queryKey: attendanceKeys.sheet(projectId, day),
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/projects/{project_id}/attendance/{day}", { params: { path: { project_id: projectId, day } } })),
    placeholderData: keepPreviousData,
    enabled: !!day,
  });
}

export function useSaveSheet(projectId: string, day: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (records: RecordIn[]) =>
      unwrap(
        await api.PUT("/api/v1/projects/{project_id}/attendance/{day}", {
          params: { path: { project_id: projectId, day } },
          body: { records },
        }),
      ),
    onSuccess: (sheet) => {
      qc.setQueryData(attendanceKeys.sheet(projectId, day), sheet);
      void qc.invalidateQueries({ queryKey: ["payroll"] });
    },
  });
}
