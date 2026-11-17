"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { type Project, useCreateProject, useUpdateProject } from "@/features/projects/api";
import { decimalString, handleFormError, nn } from "@/lib/forms";
import { t } from "@/lib/i18n";
import { PROJECT_STATUS, entries } from "@/lib/labels";

const coord = (min: number, max: number) =>
  z
    .string()
    .trim()
    .refine((v) => v === "" || (Number.isFinite(Number(v)) && Number(v) >= min && Number(v) <= max), `Between ${min} and ${max}`);

const schema = z
  .object({
    code: z.string().trim().min(1, "Required").max(30).regex(/^[A-Za-z0-9][A-Za-z0-9-]*$/, "Letters, digits and dashes"),
    name: z.string().trim().min(1, "Required").max(200),
    client_name: z.string().max(200),
    address: z.string().max(500),
    start_date: z.string().min(1, "Required"),
    expected_end_date: z.string().min(1, "Required"),
    budget: decimalString("Budget"),
    status: z.enum(["planning", "active", "on_hold", "completed"]),
    latitude: coord(-90, 90),
    longitude: coord(-180, 180),
  })
  .refine((v) => v.expected_end_date >= v.start_date, { path: ["expected_end_date"], message: "Must be on or after start" });
type Values = z.infer<typeof schema>;

function defaults(p?: Project): Values {
  return {
    code: p?.code ?? "",
    name: p?.name ?? "",
    client_name: p?.client_name ?? "",
    address: p?.address ?? "",
    start_date: p?.start_date ?? "",
    expected_end_date: p?.expected_end_date ?? "",
    budget: p ? String(Number(p.budget)) : "0",
    status: p?.status ?? "planning",
    latitude: p?.latitude != null ? String(p.latitude) : "",
    longitude: p?.longitude != null ? String(p.longitude) : "",
  };
}

export function ProjectFormDialog({
  open,
  onOpenChange,
  project,
  onSaved,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  project?: Project;
  onSaved?: (p: Project) => void;
}) {
  const create = useCreateProject();
  const update = useUpdateProject(project?.id ?? "");
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: defaults(project) });
  useEffect(() => {
    if (open) form.reset(defaults(project));
  }, [open, project, form]);

  const pending = create.isPending || update.isPending;
  const onSubmit = form.handleSubmit(async (v) => {
    const body = {
      code: v.code,
      name: v.name,
      client_name: nn(v.client_name),
      address: nn(v.address),
      start_date: v.start_date,
      expected_end_date: v.expected_end_date,
      budget: v.budget,
      status: v.status,
      latitude: nn(v.latitude),
      longitude: nn(v.longitude),
    };
    try {
      const saved = project ? await update.mutateAsync(body) : await create.mutateAsync(body);
      toast.success(project ? "Project updated" : "Project created");
      onOpenChange(false);
      onSaved?.(saved);
    } catch (err) {
      handleFormError(form, err, { PROJECT_CODE_TAKEN: "code" });
    }
  });
  const { errors } = form.formState;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{project ? "Edit project" : "New project"}</DialogTitle>
          <DialogDescription>One project = one construction site.</DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="grid max-h-[70vh] gap-4 overflow-y-auto px-0.5 sm:grid-cols-2" noValidate>
          <FormField label="Code" htmlFor="p_code" error={errors.code?.message} hint="e.g. GT-01">
            <Input id="p_code" className="uppercase" {...form.register("code")} />
          </FormField>
          <FormField label="Status" htmlFor="p_status">
            <NativeSelect id="p_status" {...form.register("status")}>
              {entries(PROJECT_STATUS).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField label="Project name" htmlFor="p_name" error={errors.name?.message} className="sm:col-span-2">
            <Input id="p_name" {...form.register("name")} />
          </FormField>
          <FormField label="Client" htmlFor="p_client" className="sm:col-span-2">
            <Input id="p_client" {...form.register("client_name")} />
          </FormField>
          <FormField label="Site address" htmlFor="p_address" className="sm:col-span-2">
            <Input id="p_address" {...form.register("address")} />
          </FormField>
          <FormField label="Start date" htmlFor="p_start" error={errors.start_date?.message}>
            <Input id="p_start" type="date" {...form.register("start_date")} />
          </FormField>
          <FormField label="Expected end" htmlFor="p_end" error={errors.expected_end_date?.message}>
            <Input id="p_end" type="date" {...form.register("expected_end_date")} />
          </FormField>
          <FormField label="Budget (PKR)" htmlFor="p_budget" error={errors.budget?.message}>
            <Input id="p_budget" inputMode="decimal" {...form.register("budget")} />
          </FormField>
          <div />
          <FormField label="Latitude" htmlFor="p_lat" error={errors.latitude?.message} hint="Optional, for CV geofence">
            <Input id="p_lat" inputMode="decimal" placeholder="24.9056" {...form.register("latitude")} />
          </FormField>
          <FormField label="Longitude" htmlFor="p_lng" error={errors.longitude?.message}>
            <Input id="p_lng" inputMode="decimal" placeholder="67.0822" {...form.register("longitude")} />
          </FormField>
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={pending}>
              {pending ? <Loader2 className="animate-spin" /> : null}
              {project ? t("common.save") : t("common.create")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
