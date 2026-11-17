import { WithParams } from "@/components/route-params";
import { ProjectSettings } from "@/features/projects/settings";

export default function ProjectSettingsPage({
  params,
}: PageProps<"/projects/[projectId]/settings">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <ProjectSettings projectId={projectId} />}
    </WithParams>
  );
}
