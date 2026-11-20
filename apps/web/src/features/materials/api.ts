import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Material = S["MaterialOut"];
export type MaterialCreate = S["MaterialCreate"];
export type Supplier = S["SupplierOut"];
export type SupplierCreate = S["SupplierCreate"];
export type StockView = S["StockView"];
export type StockRow = S["StockRow"];
export type Txn = S["TxnOut"];
export type TxnCreate = S["TxnCreate"];
export type PlanItem = S["PlanItem"];

export const materialKeys = {
  catalog: ["materials", "catalog"] as const,
  suppliers: (q: string) => ["materials", "suppliers", q] as const,
  stock: (projectId: string) => ["materials", "stock", projectId] as const,
  ledger: (projectId: string, page: number, materialId?: string) => ["materials", "ledger", projectId, page, materialId] as const,
};

export function useMaterials() {
  return useQuery({
    queryKey: materialKeys.catalog,
    queryFn: async () => unwrap(await api.GET("/api/v1/materials")),
  });
}

export function useSaveMaterial() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, body }: { id?: string; body: MaterialCreate }) =>
      id
        ? unwrap(await api.PATCH("/api/v1/materials/{material_id}", { params: { path: { material_id: id } }, body }))
        : unwrap(await api.POST("/api/v1/materials", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["materials"] }),
  });
}

export function useArchiveMaterial() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) =>
      unwrap(await api.DELETE("/api/v1/materials/{material_id}", { params: { path: { material_id: id } } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["materials"] }),
  });
}

export function useSuppliers(q = "") {
  return useQuery({
    queryKey: materialKeys.suppliers(q),
    queryFn: async () => unwrap(await api.GET("/api/v1/suppliers", { params: { query: { page_size: 100, q: q || undefined } } })),
    placeholderData: keepPreviousData,
  });
}

export function useSaveSupplier() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, body }: { id?: string; body: SupplierCreate }) =>
      id
        ? unwrap(await api.PATCH("/api/v1/suppliers/{supplier_id}", { params: { path: { supplier_id: id } }, body }))
        : unwrap(await api.POST("/api/v1/suppliers", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["materials", "suppliers"] }),
  });
}

export function useStock(projectId: string) {
  return useQuery({
    queryKey: materialKeys.stock(projectId),
    queryFn: async () => unwrap(await api.GET("/api/v1/projects/{project_id}/stock", { params: { path: { project_id: projectId } } })),
  });
}

export function useLedger(projectId: string, page: number, materialId?: string) {
  return useQuery({
    queryKey: materialKeys.ledger(projectId, page, materialId),
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/material-transactions", {
          params: { path: { project_id: projectId }, query: { page, page_size: 25, material_id: materialId } },
        }),
      ),
    placeholderData: keepPreviousData,
  });
}

export function useCreateTxn(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: TxnCreate) =>
      unwrap(await api.POST("/api/v1/projects/{project_id}/material-transactions", { params: { path: { project_id: projectId } }, body })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["materials", "stock"] });
      void qc.invalidateQueries({ queryKey: ["materials", "ledger"] });
    },
  });
}

export function useUploadTxnPhoto() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, file }: { id: string; file: File }) =>
      unwrap(
        await api.POST("/api/v1/material-transactions/{txn_id}/photo", {
          params: { path: { txn_id: id } },
          body: { file: file as unknown as string },
          bodySerializer: () => {
            const fd = new FormData();
            fd.append("file", file);
            return fd;
          },
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["materials", "ledger"] }),
  });
}

export function useSetPlans(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (items: PlanItem[]) =>
      unwrap(await api.PUT("/api/v1/projects/{project_id}/material-plans", { params: { path: { project_id: projectId } }, body: { items } })),
    onSuccess: (view) => qc.setQueryData(materialKeys.stock(projectId), view),
  });
}

// ---- materials camera (D-062) ---------------------------------------------------------------
export type CameraView = S["CameraView"];
export type Suggestion = S["SuggestionOut"];
export type SuggestionConfirm = S["SuggestionConfirm"];

export function useMaterialsCamera(projectId: string, enabled = true) {
  return useQuery({
    queryKey: ["materials", "camera", projectId],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/projects/{project_id}/materials-camera", { params: { path: { project_id: projectId } } })),
    enabled,
    refetchInterval: 30_000,
  });
}

export function useSuggestions(projectId: string, status: "pending" | "confirmed" | "dismissed", enabled = true) {
  return useQuery({
    queryKey: ["materials", "suggestions", projectId, status],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/projects/{project_id}/material-suggestions", {
          params: { path: { project_id: projectId }, query: { status, page_size: 50 } },
        }),
      ),
    enabled,
    refetchInterval: 30_000,
  });
}

export function useDecideSuggestion(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, confirm }: { id: string; confirm?: SuggestionConfirm }) => {
      const params = { path: { project_id: projectId, suggestion_id: id } };
      return confirm
        ? unwrap(await api.POST("/api/v1/projects/{project_id}/material-suggestions/{suggestion_id}/confirm", { params, body: confirm }))
        : unwrap(await api.POST("/api/v1/projects/{project_id}/material-suggestions/{suggestion_id}/dismiss", { params }));
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["materials"] });
      void qc.invalidateQueries({ queryKey: ["notifications"] });
    },
  });
}
