import { WithParams } from "@/components/route-params";
import { ProjectContracts } from "@/features/contractors/project-contracts";

export default function ProjectContractsPage({
  params,
}: PageProps<"/projects/[projectId]/contracts">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <ProjectContracts projectId={projectId} />}
    </WithParams>
  );
}
