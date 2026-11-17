import { WithParams } from "@/components/route-params";
import { ProjectShell } from "@/features/projects/project-shell";

export default function ProjectLayout({
  children,
  params,
}: LayoutProps<"/projects/[projectId]">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => (
        <ProjectShell projectId={projectId}>{children}</ProjectShell>
      )}
    </WithParams>
  );
}
