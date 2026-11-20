import Link from "next/link";

export default function NotFound() {
  return (
    <main className="bg-background grid min-h-svh place-items-center p-6 text-center">
      <div className="grid gap-2">
        <p className="text-muted-foreground text-sm font-medium">404</p>
        <h1 className="text-xl font-semibold">This page does not exist</h1>
        <p className="text-muted-foreground text-sm">The link may be old, or you may not have access to it.</p>
        <Link href="/dashboard" className="text-primary mt-2 text-sm underline">
          Go to the dashboard
        </Link>
      </div>
    </main>
  );
}
