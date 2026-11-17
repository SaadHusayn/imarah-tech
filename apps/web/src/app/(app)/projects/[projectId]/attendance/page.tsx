import { WithParams } from "@/components/route-params";
import { AttendancePage } from "@/features/attendance/attendance-sheet";

export default function ProjectAttendancePage({
  params,
}: PageProps<"/projects/[projectId]/attendance">) {
  return (
    <WithParams params={params}>
      {({ projectId }) => <AttendancePage projectId={projectId} />}
    </WithParams>
  );
}
