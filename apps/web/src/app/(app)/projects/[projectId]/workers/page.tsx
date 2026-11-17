import { WithParams } from "@/components/route-params";
import { ProjectWorkers } from "@/features/workers/project-workers";

export default function ProjectWorkersPage({
  params,
}: PageProps<"/projects/[projectId]/workers">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <ProjectWorkers projectId={projectId} />}
    </WithParams>
  );
}
