import { WithParams } from "@/components/route-params";
import { PayrollRuns } from "@/features/payroll/runs";

export default function ProjectPayrollPage({
  params,
}: PageProps<"/projects/[projectId]/payroll">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <PayrollRuns projectId={projectId} />}
    </WithParams>
  );
}
