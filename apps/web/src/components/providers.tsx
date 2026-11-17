"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "next-themes";
import { useEffect, useState } from "react";

import { Toaster } from "@/components/ui/sonner";
import { ApiError } from "@/lib/api/client";

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        refetchOnWindowFocus: false,
        retry: (count, err) => {
          // Don't retry client errors (auth, validation, not found).
          if (err instanceof ApiError && err.status < 500) return false;
          return count < 2;
        },
      },
    },
  });
}

function useServiceWorker() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    if (process.env.NODE_ENV !== "production") {
      // A worker left over from a production build on the same origin would serve stale
      // cached code in dev. Remove it and its caches.
      void navigator.serviceWorker.getRegistrations().then((regs) => {
        if (regs.length === 0) return;
        void Promise.all(regs.map((r) => r.unregister()))
          .then(() => caches.keys())
          .then((keys) => Promise.all(keys.filter((k) => k.startsWith("imarah-")).map((k) => caches.delete(k))))
          .then(() => window.location.reload());
      });
      return;
    }
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
      /* PWA is progressive: app works without it */
    });
  }, []);
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(makeQueryClient);
  useServiceWorker();
  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <QueryClientProvider client={queryClient}>
        {children}
        <Toaster richColors closeButton position="top-right" />
      </QueryClientProvider>
    </ThemeProvider>
  );
}
