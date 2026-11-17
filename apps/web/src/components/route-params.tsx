import { Loader2 } from "lucide-react";
import { Suspense } from "react";

export function PageSpinner() {
  return (
    <div className="flex justify-center py-16">
      <Loader2 className="text-muted-foreground size-6 animate-spin" aria-label="Loading" />
    </div>
  );
}

/**
 * Resolve dynamic route params inside a Suspense boundary (required by Next.js 16
 * Cache Components: params are runtime data). Use from server page/layout files:
 *
 *   export default function Page({ params }: PageProps<"/workers/[workerId]">) {
 *     return <WithParams params={params}>{({ workerId }) => <WorkerView id={workerId} />}</WithParams>;
 *   }
 */
export function WithParams<P>({
  params,
  children,
  fallback = <PageSpinner />,
}: {
  params: Promise<P>;
  children: (p: P) => React.ReactNode;
  fallback?: React.ReactNode;
}) {
  return <Suspense fallback={fallback}>{params.then(children)}</Suspense>;
}
