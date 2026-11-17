import { WithParams } from "@/components/route-params";
import { ProjectOverview } from "@/features/projects/overview";

export default function ProjectOverviewPage({
  params,
}: PageProps<"/projects/[projectId]">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <ProjectOverview projectId={projectId} />}
    </WithParams>
  );
}
