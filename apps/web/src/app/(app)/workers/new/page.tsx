"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef } from "react";
import type { UseFormReturn } from "react-hook-form";
import { toast } from "sonner";

import { PageHeader } from "@/components/page-header";
import { useCreateWorker } from "@/features/workers/api";
import { WorkerForm, type WorkerFormValues } from "@/features/workers/worker-form";
import { handleFormError, nn } from "@/lib/forms";

export default function NewWorkerPage() {
  const router = useRouter();
  const create = useCreateWorker();
  const formRef = useRef<UseFormReturn<WorkerFormValues> | null>(null);

  return (
    <>
      <Link href="/workers" className="text-muted-foreground hover:text-foreground mb-2 inline-flex items-center gap-1 text-sm">
        <ArrowLeft className="size-4" /> Workers
      </Link>
      <PageHeader title="Add worker" description="Register a worker, then upload a photo and assign them to a project." />
      <div className="max-w-3xl">
        <WorkerForm
          pending={create.isPending}
          formRef={(f) => (formRef.current = f)}
          onCancel={() => router.back()}
          onSubmit={async (v) => {
            try {
              const w = await create.mutateAsync({
                full_name: v.full_name,
                father_name: nn(v.father_name),
                cnic: v.cnic,
                phone: nn(v.phone),
                contractor_id: nn(v.contractor_id),
                trade: v.trade,
                skill_level: v.skill_level,
                join_date: v.join_date,
                emergency_contact_name: nn(v.emergency_contact_name),
                emergency_contact_phone: nn(v.emergency_contact_phone),
                address: nn(v.address),
                payment_account_type: (nn(v.payment_account_type) as "bank" | "jazzcash" | "easypaisa" | null) ?? null,
                payment_account_number: nn(v.payment_account_number),
                biometric_consent: v.biometric_consent,
                wage_type: v.wage_type,
                rate: v.rate,
              });
              toast.success(`${w.full_name} added`);
              router.replace(`/workers/${w.id}`);
            } catch (err) {
              if (formRef.current) handleFormError(formRef.current, err, { CNIC_TAKEN: "cnic" });
            }
          }}
        />
      </div>
    </>
  );
}
