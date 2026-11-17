import createClient from "openapi-fetch";

import type { paths } from "@/lib/api/schema";
import { refreshSession } from "@/lib/auth/session";
import { getAccessToken } from "@/lib/auth/store";

export type ApiErrorBody = {
  error: { code: string; message: string; details?: Record<string, unknown> };
};

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: Record<string, unknown> = {},
  ) {
    super(message);
  }

  /** Field-level errors from a 422 VALIDATION_ERROR, keyed by the last `loc` segment. */
  fieldErrors(): Record<string, string> {
    const errors = (this.details?.errors ?? []) as { loc?: (string | number)[]; msg?: string }[];
    const out: Record<string, string> = {};
    for (const e of errors) {
      const key = e.loc?.[e.loc.length - 1];
      if (typeof key === "string" && e.msg) out[key] = e.msg.replace(/^Value error, /, "");
    }
    return out;
  }
}

const isAuthCall = (url: string) => new URL(url, "http://x").pathname.startsWith("/api/v1/auth/");

function withToken(req: Request): Request {
  const token = getAccessToken();
  if (token) req.headers.set("Authorization", `Bearer ${token}`);
  return req;
}

/** Adds the bearer token; on 401 refreshes once and retries the original request. */
async function fetchWithAuth(request: Request): Promise<Response> {
  const retry = request.clone();
  const res = await fetch(withToken(request));
  if (res.status !== 401 || isAuthCall(request.url)) return res;
  const refreshed = await refreshSession();
  if (!refreshed) return res;
  return fetch(withToken(retry));
}

export const api = createClient<paths>({ baseUrl: "", fetch: fetchWithAuth });

/** Unwrap an openapi-fetch result, throwing ApiError on failure. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || !result.response.ok) {
    const body = result.error as Partial<ApiErrorBody> | undefined;
    throw new ApiError(
      result.response.status,
      body?.error?.code ?? "HTTP_ERROR",
      body?.error?.message ?? `Request failed (${result.response.status})`,
      body?.error?.details ?? {},
    );
  }
  return result.data as T;
}

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return "Something went wrong";
}

/** Authenticated file download (PDF/CSV): fetch as blob, then save with the server's filename. */
export async function downloadFile(path: string, fallbackName: string): Promise<void> {
  const res = await fetchWithAuth(new Request(path));
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as Partial<ApiErrorBody> | null;
    throw new ApiError(res.status, body?.error?.code ?? "HTTP_ERROR", body?.error?.message ?? "Download failed");
  }
  const blob = await res.blob();
  const match = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "");
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = match?.[1] ?? fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
