"use client";

import { AlertTriangle, RotateCcw } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

/** Any unexpected render error inside the app shell: keep the shell, offer a retry. */
export default function AppError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <Card className="mx-auto mt-10 max-w-md">
      <CardContent className="grid justify-items-center gap-3 py-6 text-center">
        <AlertTriangle className="text-destructive size-8" />
        <div>
          <p className="font-medium">Something went wrong on this page</p>
          <p className="text-muted-foreground text-sm">
            Your data is safe. Try again, or go back to the dashboard.
            {error.digest ? <span className="block text-xs">Reference: {error.digest}</span> : null}
          </p>
        </div>
        <div className="flex gap-2">
          <Button onClick={reset}>
            <RotateCcw /> Try again
          </Button>
          <Button variant="outline" nativeButton={false} render={<Link href="/dashboard" />}>
            Dashboard
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
