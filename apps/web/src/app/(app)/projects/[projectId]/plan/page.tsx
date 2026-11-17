import { WithParams } from "@/components/route-params";
import { ProjectPlan } from "@/features/projects/plan";

export default function ProjectPlanPage({
  params,
}: PageProps<"/projects/[projectId]/plan">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <ProjectPlan projectId={projectId} />}
    </WithParams>
  );
}
