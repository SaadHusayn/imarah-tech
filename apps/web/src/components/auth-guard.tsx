"use client";

import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { refreshSession } from "@/lib/auth/session";
import { useAuth } from "@/lib/auth/store";

/**
 * Client-side session bootstrap for the authenticated area.
 *
 * The refresh cookie is scoped to /api/v1/auth, so the server can't see it on page
 * requests; all data is fetched client-side with the in-memory access token, so a
 * client guard is sufficient (no sensitive data is server-rendered).
 */
export function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const status = useAuth((s) => s.status);
  const mustChange = useAuth((s) => s.user?.must_change_password ?? false);

  useEffect(() => {
    if (status === "unknown") {
      void refreshSession().then((ok) => {
        if (!ok) useAuth.getState().clear();
      });
    }
  }, [status]);

  useEffect(() => {
    if (status === "anonymous") {
      const next = window.location.pathname + window.location.search;
      router.replace(`/login?next=${encodeURIComponent(next)}`);
    } else if (status === "authenticated" && mustChange) {
      router.replace("/change-password");
    }
  }, [status, mustChange, router]);

  if (status !== "authenticated" || mustChange) {
    return (
      <div className="flex min-h-svh items-center justify-center">
        <Loader2 className="text-muted-foreground size-6 animate-spin" aria-label="Loading" />
      </div>
    );
  }
  return <>{children}</>;
}

/** Redirect already-signed-in users away from /login and /signup. */
export function GuestOnly({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const status = useAuth((s) => s.status);

  useEffect(() => {
    if (status === "unknown") void refreshSession();
    if (status === "authenticated") router.replace("/dashboard");
  }, [status, router]);

  return <>{children}</>;
}
