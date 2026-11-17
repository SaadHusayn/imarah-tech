import { useAuth, type Me } from "@/lib/auth/store";

const AUTH_BASE = "/api/v1/auth";

type TokenResponse = { access_token: string; user: Me };

let inflight: Promise<boolean> | null = null;

/**
 * Exchange the httpOnly refresh cookie for a new access token.
 * Single-flight: concurrent 401s share one refresh request (the server rotates the
 * token on every call, so parallel refreshes would trip reuse detection).
 */
export function refreshSession(): Promise<boolean> {
  if (!inflight) {
    inflight = doRefresh().finally(() => {
      inflight = null;
    });
  }
  return inflight;
}

async function doRefresh(): Promise<boolean> {
  try {
    const res = await fetch(`${AUTH_BASE}/refresh`, {
      method: "POST",
      credentials: "same-origin",
    });
    if (!res.ok) {
      useAuth.getState().clear();
      return false;
    }
    const body = (await res.json()) as TokenResponse;
    useAuth.getState().setSession(body.access_token, body.user);
    return true;
  } catch {
    // Network failure: keep current state; caller decides.
    return false;
  }
}

export function applyTokenResponse(body: TokenResponse) {
  useAuth.getState().setSession(body.access_token, body.user);
}

export async function logout() {
  try {
    await fetch(`${AUTH_BASE}/logout`, { method: "POST", credentials: "same-origin" });
  } finally {
    useAuth.getState().clear();
  }
}
