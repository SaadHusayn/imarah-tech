import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Contractor = S["ContractorOut"];
export type ContractorCreate = S["ContractorCreate"];
export type ContractorUpdate = S["ContractorUpdate"];
export type Contract = S["ContractOut"];
export type ContractCreate = S["ContractCreate"];
export type ContractUpdate = S["ContractUpdate"];
export type Payment = S["PaymentOut"];
export type PaymentCreate = S["PaymentCreate"];

export const contractorKeys = {
  all: ["contractors"] as const,
  list: (f: object) => ["contractors", "list", f] as const,
  detail: (id: string) => ["contractors", id] as const,
};
export const contractKeys = {
  all: ["contracts"] as const,
  list: (f: object) => ["contracts", "list", f] as const,
  payments: (id: string) => ["contracts", id, "payments"] as const,
};

export function useContractors(f: { page?: number; q?: string; status?: "active" | "inactive"; pageSize?: number } = {}, enabled = true) {
  return useQuery({
    queryKey: contractorKeys.list(f),
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/contractors", {
          params: { query: { page: f.page ?? 1, page_size: f.pageSize ?? 25, q: f.q || undefined, status: f.status } },
        }),
      ),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useContractor(id: string) {
  return useQuery({
    queryKey: contractorKeys.detail(id),
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/contractors/{contractor_id}", { params: { path: { contractor_id: id } } })),
  });
}

export function useSaveContractor() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, body }: { id?: string; body: ContractorCreate | ContractorUpdate }) =>
      id
        ? unwrap(await api.PATCH("/api/v1/contractors/{contractor_id}", { params: { path: { contractor_id: id } }, body }))
        : unwrap(await api.POST("/api/v1/contractors", { body: body as ContractorCreate })),
    onSuccess: () => qc.invalidateQueries({ queryKey: contractorKeys.all }),
  });
}

export function useCreateContractorLogin(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: { email: string; full_name?: string | null }) =>
      unwrap(await api.POST("/api/v1/contractors/{contractor_id}/login", { params: { path: { contractor_id: id } }, body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: contractorKeys.detail(id) }),
  });
}

export function useContracts(
  f: { page?: number; project_id?: string; contractor_id?: string; status?: Contract["status"] } = {},
  enabled = true,
) {
  return useQuery({
    queryKey: contractKeys.list(f),
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/contracts", {
          params: {
            query: {
              page: f.page ?? 1,
              page_size: 100,
              project_id: f.project_id,
              contractor_id: f.contractor_id,
              status: f.status,
            },
          },
        }),
      ),
    enabled,
  });
}

export function useContract(id: string | undefined) {
  return useQuery({
    queryKey: ["contracts", "detail", id],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/contracts/{contract_id}", { params: { path: { contract_id: id! } } })),
    enabled: !!id,
  });
}

export function useSaveContract() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, body }: { id?: string; body: ContractCreate | ContractUpdate }) =>
      id
        ? unwrap(await api.PATCH("/api/v1/contracts/{contract_id}", { params: { path: { contract_id: id } }, body }))
        : unwrap(await api.POST("/api/v1/contracts", { body: body as ContractCreate })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: contractKeys.all });
      void qc.invalidateQueries({ queryKey: ["projects"] }); // contractor scope may change
    },
  });
}

export function usePayments(contractId: string, enabled = true) {
  return useQuery({
    queryKey: contractKeys.payments(contractId),
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/contracts/{contract_id}/payments", { params: { path: { contract_id: contractId } } })),
    enabled,
  });
}

export function useAddPayment(contractId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: PaymentCreate) =>
      unwrap(await api.POST("/api/v1/contracts/{contract_id}/payments", { params: { path: { contract_id: contractId } }, body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: contractKeys.all }),
  });
}

export function useArchivePayment(contractId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (paymentId: string) =>
      unwrap(await api.DELETE("/api/v1/contractor-payments/{payment_id}", { params: { path: { payment_id: paymentId } } })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: contractKeys.all });
      void qc.invalidateQueries({ queryKey: contractKeys.payments(contractId) });
    },
  });
}
