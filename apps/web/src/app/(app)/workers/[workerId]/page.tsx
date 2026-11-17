import { WithParams } from "@/components/route-params";
import { WorkerProfile } from "@/features/workers/worker-profile";

export default function WorkerPage({ params }: PageProps<"/workers/[workerId]">) {
  return <WithParams params={params}>{({ workerId }) => <WorkerProfile workerId={workerId} />}</WithParams>;
}
