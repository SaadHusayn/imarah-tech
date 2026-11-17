"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { useContractors } from "@/features/contractors/api";
import type { Worker } from "@/features/workers/api";
import { useAuth } from "@/lib/auth/store";
import { cnicSchema, decimalString, todayISO } from "@/lib/forms";
import { t } from "@/lib/i18n";
import { ACCOUNT_TYPE, SKILL, TRADE, WAGE_TYPE, WORKER_STATUS, entries } from "@/lib/labels";

const base = {
  full_name: z.string().trim().min(1, "Required").max(200),
  father_name: z.string().max(200),
  cnic: cnicSchema,
  phone: z.string().max(30),
  contractor_id: z.string(),
  trade: z.enum(["mason", "carpenter", "electrician", "plumber", "steel_fixer", "labourer", "helper", "other"]),
  skill_level: z.enum(["skilled", "semi_skilled", "unskilled"]),
  join_date: z.string().min(1, "Required"),
  status: z.enum(["active", "inactive", "left"]),
  emergency_contact_name: z.string().max(200),
  emergency_contact_phone: z.string().max(30),
  address: z.string().max(500),
  payment_account_type: z.string(),
  payment_account_number: z.string().max(50),
  biometric_consent: z.boolean(),
};

const createSchema = z.object({
  ...base,
  wage_type: z.enum(["daily", "monthly"]),
  rate: decimalString("Rate", { allowZero: false }),
});
const editSchema = z.object({ ...base, wage_type: z.string(), rate: z.string() });

export type WorkerFormValues = z.infer<typeof createSchema>;

export function workerDefaults(w?: Worker): WorkerFormValues {
  return {
    full_name: w?.full_name ?? "",
    father_name: w?.father_name ?? "",
    cnic: w?.cnic ?? "",
    phone: w?.phone ?? "",
    contractor_id: w?.contractor_id ?? "",
    trade: w?.trade ?? "labourer",
    skill_level: w?.skill_level ?? "unskilled",
    join_date: w?.join_date ?? todayISO(),
    status: w?.status ?? "active",
    emergency_contact_name: w?.emergency_contact_name ?? "",
    emergency_contact_phone: w?.emergency_contact_phone ?? "",
    address: w?.address ?? "",
    payment_account_type: w?.payment_account_type ?? "",
    payment_account_number: w?.payment_account_number ?? "",
    biometric_consent: w?.biometric_consent ?? false,
    wage_type: "daily",
    rate: "",
  };
}

export function WorkerForm({
  worker,
  pending,
  onSubmit,
  onCancel,
  formRef,
}: {
  worker?: Worker;
  pending: boolean;
  onSubmit: (v: WorkerFormValues) => Promise<void>;
  onCancel: () => void;
  formRef?: (f: ReturnType<typeof useForm<WorkerFormValues>>) => void;
}) {
  const role = useAuth((s) => s.user?.role);
  const isContractor = role === "contractor";
  const contractors = useContractors({ pageSize: 100, status: "active" }, !isContractor);
  const form = useForm<WorkerFormValues>({
    resolver: zodResolver(worker ? (editSchema as unknown as typeof createSchema) : createSchema),
    defaultValues: workerDefaults(worker),
  });
  formRef?.(form);
  const { errors } = form.formState;

  return (
    <form onSubmit={form.handleSubmit(onSubmit)} className="grid gap-4" noValidate>
      <Card>
        <CardHeader>
          <CardTitle>Identity</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <FormField label="Full name" htmlFor="w_name" error={errors.full_name?.message}>
            <Input id="w_name" autoComplete="off" {...form.register("full_name")} />
          </FormField>
          <FormField label="Father's name" htmlFor="w_father">
            <Input id="w_father" {...form.register("father_name")} />
          </FormField>
          <FormField label="CNIC" htmlFor="w_cnic" error={errors.cnic?.message} hint="13 digits, dashes optional">
            <Input id="w_cnic" inputMode="numeric" placeholder="42101-1234567-1" {...form.register("cnic")} />
          </FormField>
          <FormField label="Phone" htmlFor="w_phone">
            <Input id="w_phone" type="tel" placeholder="0300-1234567" {...form.register("phone")} />
          </FormField>
          <FormField label="Address" htmlFor="w_address" className="sm:col-span-2">
            <Input id="w_address" {...form.register("address")} />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Work</CardTitle>
          {isContractor ? <CardDescription>Workers you add are registered under your company.</CardDescription> : null}
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          {!isContractor ? (
            <FormField label="Employer" htmlFor="w_contractor" hint="Contractor who supplies this worker, or direct hire">
              <NativeSelect id="w_contractor" {...form.register("contractor_id")}>
                <option value="">Direct hire (company)</option>
                {contractors.data?.items.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                    {c.company_name ? ` (${c.company_name})` : ""}
                  </option>
                ))}
              </NativeSelect>
            </FormField>
          ) : null}
          <FormField label="Joined on" htmlFor="w_join" error={errors.join_date?.message}>
            <Input id="w_join" type="date" {...form.register("join_date")} />
          </FormField>
          <FormField label="Trade" htmlFor="w_trade">
            <NativeSelect id="w_trade" {...form.register("trade")}>
              {entries(TRADE).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField label="Skill level" htmlFor="w_skill">
            <NativeSelect id="w_skill" {...form.register("skill_level")}>
              {entries(SKILL).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          {worker ? (
            <FormField label="Status" htmlFor="w_status">
              <NativeSelect id="w_status" {...form.register("status")}>
                {entries(WORKER_STATUS).map(([k, l]) => (
                  <option key={k} value={k}>
                    {l}
                  </option>
                ))}
              </NativeSelect>
            </FormField>
          ) : (
            <>
              <FormField label="Wage type" htmlFor="w_wage_type">
                <NativeSelect id="w_wage_type" {...form.register("wage_type")}>
                  {entries(WAGE_TYPE).map(([k, l]) => (
                    <option key={k} value={k}>
                      {l}
                    </option>
                  ))}
                </NativeSelect>
              </FormField>
              <FormField label="Rate (PKR)" htmlFor="w_rate" error={errors.rate?.message} hint="Per day, or per month for salaried staff">
                <Input id="w_rate" inputMode="decimal" {...form.register("rate")} />
              </FormField>
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Emergency contact &amp; payment account</CardTitle>
          <CardDescription>Payment account is for reference only; no money moves through the app.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <FormField label="Emergency contact name" htmlFor="w_ec_name">
            <Input id="w_ec_name" {...form.register("emergency_contact_name")} />
          </FormField>
          <FormField label="Emergency contact phone" htmlFor="w_ec_phone">
            <Input id="w_ec_phone" type="tel" {...form.register("emergency_contact_phone")} />
          </FormField>
          <FormField label="Account type" htmlFor="w_acct_type">
            <NativeSelect id="w_acct_type" {...form.register("payment_account_type")}>
              <option value="">None</option>
              {entries(ACCOUNT_TYPE).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField label="Account number" htmlFor="w_acct_no">
            <Input id="w_acct_no" {...form.register("payment_account_number")} />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardContent>
          <Controller
            control={form.control}
            name="biometric_consent"
            render={({ field }) => (
              <label className="flex items-start gap-3 text-sm">
                <Checkbox checked={field.value} onCheckedChange={field.onChange} className="mt-0.5" />
                <span>
                  <span className="font-medium">Worker consents to face recognition</span>
                  <span className="text-muted-foreground block">
                    Needed for camera attendance and safety identification. The photo is used only for this purpose.
                  </span>
                </span>
              </label>
            )}
          />
        </CardContent>
      </Card>

      <div className="bg-background/95 sticky bottom-0 -mx-4 flex justify-end gap-2 border-t px-4 py-3 sm:static sm:mx-0 sm:border-0 sm:p-0">
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" disabled={pending}>
          {pending ? <Loader2 className="animate-spin" /> : null}
          {worker ? t("common.save") : "Add worker"}
        </Button>
      </div>
    </form>
  );
}
