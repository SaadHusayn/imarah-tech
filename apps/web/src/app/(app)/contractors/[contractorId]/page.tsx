import { WithParams } from "@/components/route-params";
import { ContractorDetail } from "@/features/contractors/contractor-detail";

export default function ContractorPage({ params }: PageProps<"/contractors/[contractorId]">) {
  return <WithParams params={params}>{({ contractorId }) => <ContractorDetail contractorId={contractorId} />}</WithParams>;
}
