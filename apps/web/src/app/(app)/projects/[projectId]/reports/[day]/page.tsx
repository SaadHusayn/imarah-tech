import { WithParams } from "@/components/route-params";
import { DprPage } from "@/features/progress/dpr-page";

export default function DailyReportPage({
  params,
}: PageProps<"/projects/[projectId]/reports/[day]">) {
  return (
    <WithParams params={params}>
      {({ projectId, day }) => <DprPage projectId={projectId} day={day} />}
    </WithParams>
  );
}
