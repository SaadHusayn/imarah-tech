import { WithParams } from "@/components/route-params";
import { ProjectSafety } from "@/features/safety/project-safety";

export default function ProjectSafetyPage({
  params,
}: PageProps<"/projects/[projectId]/safety">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <ProjectSafety projectId={projectId} />}
    </WithParams>
  );
}
