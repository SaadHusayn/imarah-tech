import { create } from "zustand";

import type { components } from "@/lib/api/schema";

export type Me = components["schemas"]["MeOut"];
export type Role = Me["role"];

type Status = "unknown" | "authenticated" | "anonymous";

interface AuthState {
  /** Access token lives only in memory (never localStorage) — see docs/03-architecture.md §4.3. */
  accessToken: string | null;
  user: Me | null;
  status: Status;
  setSession: (accessToken: string, user: Me) => void;
  setUser: (user: Me) => void;
  clear: () => void;
}

export const useAuth = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  status: "unknown",
  setSession: (accessToken, user) => set({ accessToken, user, status: "authenticated" }),
  setUser: (user) => set({ user }),
  clear: () => set({ accessToken: null, user: null, status: "anonymous" }),
}));

export const getAccessToken = () => useAuth.getState().accessToken;

export function hasRole(user: Me | null, ...roles: Role[]): boolean {
  return !!user && roles.includes(user.role);
}
