import { WithParams } from "@/components/route-params";
import { ProjectMaterials } from "@/features/materials/project-materials";

export default function ProjectMaterialsPage({
  params,
}: PageProps<"/projects/[projectId]/materials">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <ProjectMaterials projectId={projectId} />}
    </WithParams>
  );
}
