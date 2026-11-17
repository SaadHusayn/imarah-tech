import { WithParams } from "@/components/route-params";
import { DprList } from "@/features/progress/dpr-list";

export default function ProjectReportsPage({
  params,
}: PageProps<"/projects/[projectId]/reports">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <DprList projectId={projectId} />}
    </WithParams>
  );
}
