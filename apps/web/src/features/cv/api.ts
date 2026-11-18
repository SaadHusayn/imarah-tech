import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type CvDevice = S["DeviceOut"];
export type CvDeviceCreate = S["DeviceCreate"];
export type CvDeviceUpdate = S["DeviceUpdate"];
export type CvStatus = S["CvStatusOut"];
export type Sighting = S["SightingOut"];

/** Where the local CV station service runs (on the site laptop). */
export const STATION_URL = (
  process.env.NEXT_PUBLIC_CV_STATION_URL ?? "http://localhost:8200"
).replace(/\/$/, "");

export function useCvDevices() {
  return useQuery({
    queryKey: ["cv-devices"],
    queryFn: async () => unwrap(await api.GET("/api/v1/cv-devices")),
    refetchInterval: 30_000,
  });
}

export function useCreateCvDevice() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: CvDeviceCreate) =>
      unwrap(await api.POST("/api/v1/cv-devices", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["cv-devices"] }),
  });
}

export function useUpdateCvDevice() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, body }: { id: string; body: CvDeviceUpdate }) =>
      unwrap(
        await api.PATCH("/api/v1/cv-devices/{device_id}", {
          params: { path: { device_id: id } },
          body,
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["cv-devices"] }),
  });
}

export function useRotateCvKey() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) =>
      unwrap(
        await api.POST("/api/v1/cv-devices/{device_id}/rotate-key", {
          params: { path: { device_id: id } },
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["cv-devices"] }),
  });
}

export function useCvStatus(projectId: string) {
  return useQuery({
    queryKey: ["cv-status", projectId],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/cv-status", {
          params: { path: { project_id: projectId } },
        }),
      ),
    refetchInterval: 30_000,
  });
}

export function useSightings(
  projectId: string,
  day: string,
  workerId: string | null,
) {
  return useQuery({
    queryKey: ["sightings", projectId, day, workerId],
    queryFn: async () =>
      unwrap(
        await api.GET(
          "/api/v1/projects/{project_id}/attendance/{day}/sightings",
          {
            params: {
              path: { project_id: projectId, day },
              query: { worker_id: workerId ?? undefined },
            },
          },
        ),
      ),
    enabled: !!workerId,
  });
}
