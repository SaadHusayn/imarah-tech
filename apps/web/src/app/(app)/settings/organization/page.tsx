"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { ImageUp, Loader2 } from "lucide-react";
import { useEffect, useRef } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { type Org, useOrg, useUpdateOrg, useUploadLogo } from "@/features/org/api";
import { ApiError, errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { t } from "@/lib/i18n";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TIMEZONES = ["Asia/Karachi", "Asia/Dubai", "Asia/Riyadh", "Asia/Kolkata", "Europe/London", "UTC"];

const num = (label: string) =>
  z.string().trim().min(1, `${label} is required`).refine((v) => Number.isFinite(Number(v)), "Must be a number");

const schema = z
  .object({
    name: z.string().trim().min(1, "Required").max(200),
    timezone: z.string().min(1),
    currency: z.string().trim().length(3, "3-letter code"),
    pay_period: z.enum(["weekly", "monthly"]),
    week_start: z.string(),
    work_days: z.array(z.number()).min(1, "Pick at least one working day"),
    shift_start: z.string().min(1, "Required"),
    shift_end: z.string().min(1, "Required"),
    break_minutes: num("Break"),
    ot_multiplier: num("Multiplier"),
    full_day_hours: num("Full day"),
    half_day_hours: num("Half day"),
    insurance_expiry_days: num("Window"),
  })
  .refine((v) => v.shift_end > v.shift_start, { path: ["shift_end"], message: "Must be after shift start" })
  .refine((v) => Number(v.half_day_hours) < Number(v.full_day_hours), {
    path: ["half_day_hours"],
    message: "Must be less than full day",
  });
type Values = z.infer<typeof schema>;

const hhmm = (v: string) => v.slice(0, 5);

function toValues(org: Org): Values {
  const s = org.settings;
  return {
    name: org.name,
    timezone: org.timezone,
    currency: org.currency,
    pay_period: s.pay_period ?? "weekly",
    week_start: String(s.week_start ?? 0),
    work_days: s.work_days ?? [0, 1, 2, 3, 4, 5],
    shift_start: hhmm(String(s.shift_start ?? "08:00")),
    shift_end: hhmm(String(s.shift_end ?? "17:00")),
    break_minutes: String(s.break_minutes ?? 60),
    ot_multiplier: String(s.ot_multiplier ?? "1.5"),
    full_day_hours: String(s.full_day_hours ?? "7"),
    half_day_hours: String(s.half_day_hours ?? "3.5"),
    insurance_expiry_days: String(s.insurance_expiry_days ?? 30),
  };
}

export default function OrganizationSettingsPage() {
  const isAdmin = useAuth((s) => s.user?.role === "org_admin");
  const { data: org, isLoading } = useOrg();
  const update = useUpdateOrg();
  const upload = useUploadLogo();
  const fileRef = useRef<HTMLInputElement>(null);

  const form = useForm<Values>({ resolver: zodResolver(schema) });
  useEffect(() => {
    if (org) form.reset(toValues(org));
  }, [org, form]);

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      await update.mutateAsync({
        name: v.name,
        timezone: v.timezone,
        currency: v.currency.toUpperCase(),
        settings: {
          pay_period: v.pay_period,
          week_start: Number(v.week_start),
          work_days: v.work_days,
          shift_start: v.shift_start,
          shift_end: v.shift_end,
          break_minutes: Number(v.break_minutes),
          ot_multiplier: v.ot_multiplier,
          full_day_hours: v.full_day_hours,
          half_day_hours: v.half_day_hours,
          insurance_expiry_days: Number(v.insurance_expiry_days),
        },
      });
      toast.success("Organization settings saved");
    } catch (err) {
      if (err instanceof ApiError) {
        for (const [field, msg] of Object.entries(err.fieldErrors())) {
          if (field in v) form.setError(field as keyof Values, { message: msg });
        }
      }
      toast.error(errorMessage(err));
    }
  });

  if (isLoading || !org) {
    return (
      <div className="grid gap-4">
        <Skeleton className="h-8 w-60" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  const { errors, isDirty } = form.formState;
  const disabled = !isAdmin;

  return (
    <>
      <PageHeader
        title="Organization"
        description={isAdmin ? "Company profile and the rules used for attendance and payroll." : "Read-only — only admins can change these."}
      />
      <form onSubmit={onSubmit} className="grid gap-6" noValidate>
        <fieldset disabled={disabled} className="grid gap-6 disabled:opacity-90">
          <Card>
            <CardHeader>
              <CardTitle>Company</CardTitle>
              <CardDescription>Shown in the header and on reports.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="flex items-center gap-4 sm:col-span-2">
                <div className="bg-muted flex size-16 items-center justify-center overflow-hidden rounded-lg border">
                  {org.logo_url ? (
                    // eslint-disable-next-line @next/next/no-img-element -- presigned URL
                    <img src={org.logo_url} alt="Company logo" className="size-full object-contain" />
                  ) : (
                    <ImageUp className="text-muted-foreground size-6" />
                  )}
                </div>
                {isAdmin ? (
                  <>
                    <input
                      ref={fileRef}
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      className="hidden"
                      onChange={async (e) => {
                        const file = e.target.files?.[0];
                        e.target.value = "";
                        if (!file) return;
                        try {
                          await upload.mutateAsync(file);
                          toast.success("Logo updated");
                        } catch (err) {
                          toast.error(errorMessage(err));
                        }
                      }}
                    />
                    <Button type="button" variant="outline" onClick={() => fileRef.current?.click()} disabled={upload.isPending}>
                      {upload.isPending ? <Loader2 className="animate-spin" /> : <ImageUp />}
                      Upload logo
                    </Button>
                  </>
                ) : null}
              </div>
              <FormField label="Company name" htmlFor="name" error={errors.name?.message} className="sm:col-span-2">
                <Input id="name" aria-invalid={!!errors.name} {...form.register("name")} />
              </FormField>
              <FormField label="Timezone" htmlFor="timezone" error={errors.timezone?.message}>
                <NativeSelect id="timezone" {...form.register("timezone")}>
                  {[...new Set([org.timezone, ...TIMEZONES])].map((tz) => (
                    <option key={tz} value={tz}>
                      {tz}
                    </option>
                  ))}
                </NativeSelect>
              </FormField>
              <FormField label="Currency" htmlFor="currency" error={errors.currency?.message}>
                <Input id="currency" maxLength={3} className="uppercase" {...form.register("currency")} />
              </FormField>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Work week &amp; shift</CardTitle>
              <CardDescription>Defaults for the daily attendance sheet and payroll.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="grid gap-2 sm:col-span-2">
                <Label>Working days</Label>
                <Controller
                  control={form.control}
                  name="work_days"
                  render={({ field }) => (
                    <div className="flex flex-wrap gap-3">
                      {DAYS.map((d, i) => (
                        <label key={d} className="flex items-center gap-2 text-sm">
                          <Checkbox
                            checked={field.value?.includes(i)}
                            disabled={disabled}
                            onCheckedChange={(checked) =>
                              field.onChange(
                                checked
                                  ? [...(field.value ?? []), i].sort()
                                  : (field.value ?? []).filter((x) => x !== i),
                              )
                            }
                          />
                          {d}
                        </label>
                      ))}
                    </div>
                  )}
                />
                {errors.work_days ? <p className="text-destructive text-xs">{errors.work_days.message}</p> : null}
              </div>
              <FormField label="Shift start" htmlFor="shift_start" error={errors.shift_start?.message}>
                <Input id="shift_start" type="time" {...form.register("shift_start")} />
              </FormField>
              <FormField label="Shift end" htmlFor="shift_end" error={errors.shift_end?.message}>
                <Input id="shift_end" type="time" {...form.register("shift_end")} />
              </FormField>
              <FormField label="Break (minutes)" htmlFor="break_minutes" error={errors.break_minutes?.message}>
                <Input id="break_minutes" inputMode="numeric" {...form.register("break_minutes")} />
              </FormField>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Payroll &amp; attendance rules</CardTitle>
              <CardDescription>Used when payroll is generated from attendance.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <FormField label="Pay period" htmlFor="pay_period">
                <NativeSelect id="pay_period" {...form.register("pay_period")}>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </NativeSelect>
              </FormField>
              <FormField label="Week starts on" htmlFor="week_start">
                <NativeSelect id="week_start" {...form.register("week_start")}>
                  {DAYS.map((d, i) => (
                    <option key={d} value={String(i)}>
                      {d}
                    </option>
                  ))}
                </NativeSelect>
              </FormField>
              <FormField label="Overtime multiplier" htmlFor="ot_multiplier" error={errors.ot_multiplier?.message} hint="e.g. 1.5 × hourly rate">
                <Input id="ot_multiplier" inputMode="decimal" {...form.register("ot_multiplier")} />
              </FormField>
              <FormField label="Insurance expiry warning (days)" htmlFor="insurance_expiry_days" error={errors.insurance_expiry_days?.message}>
                <Input id="insurance_expiry_days" inputMode="numeric" {...form.register("insurance_expiry_days")} />
              </FormField>
              <FormField label="Full day = at least (hours)" htmlFor="full_day_hours" error={errors.full_day_hours?.message}>
                <Input id="full_day_hours" inputMode="decimal" {...form.register("full_day_hours")} />
              </FormField>
              <FormField label="Half day = at least (hours)" htmlFor="half_day_hours" error={errors.half_day_hours?.message}>
                <Input id="half_day_hours" inputMode="decimal" {...form.register("half_day_hours")} />
              </FormField>
            </CardContent>
          </Card>
        </fieldset>

        {isAdmin ? (
          <div className="bg-background/95 sticky bottom-0 -mx-4 flex justify-end gap-2 border-t px-4 py-3 sm:static sm:mx-0 sm:border-0 sm:p-0">
            <Button type="button" variant="outline" disabled={!isDirty || update.isPending} onClick={() => form.reset(toValues(org))}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={!isDirty || update.isPending}>
              {update.isPending ? <Loader2 className="animate-spin" /> : null}
              {update.isPending ? t("common.saving") : t("common.save")}
            </Button>
          </div>
        ) : null}
      </form>
    </>
  );
}
