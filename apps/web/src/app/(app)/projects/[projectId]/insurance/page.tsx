import { WithParams } from "@/components/route-params";
import { ProjectInsurance } from "@/features/insurance/project-insurance";

export default function ProjectInsurancePage({
  params,
}: PageProps<"/projects/[projectId]/insurance">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <ProjectInsurance projectId={projectId} />}
    </WithParams>
  );
}
