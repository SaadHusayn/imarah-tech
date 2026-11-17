import { WithParams } from "@/components/route-params";
import { PayrollRunView } from "@/features/payroll/run-view";

export default function PayrollRunPage({
  params,
}: PageProps<"/projects/[projectId]/payroll/[runId]">) {
  return (
    <WithParams params={params}>
      {({ projectId, runId }) => (
        <PayrollRunView projectId={projectId} runId={runId} />
      )}
    </WithParams>
  );
}
