import { WifiOff } from "lucide-react";

export const metadata = { title: "Offline" };

/** Served by the service worker when a page isn't available offline. */
export default function OfflinePage() {
  return (
    <main className="flex min-h-svh flex-col items-center justify-center gap-3 p-6 text-center">
      <WifiOff className="text-muted-foreground size-10" />
      <h1 className="text-xl font-semibold">You&apos;re offline</h1>
      <p className="text-muted-foreground max-w-sm text-sm">
        Imarah.Tech needs a connection to load and save site data. Reconnect and try again.
      </p>
    </main>
  );
}
