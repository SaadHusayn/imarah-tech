"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useEffect } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { type Contractor, useSaveContractor } from "@/features/contractors/api";
import { handleFormError, nn } from "@/lib/forms";
import { t } from "@/lib/i18n";

const schema = z
  .object({
    type: z.enum(["individual", "firm"]),
    name: z.string().trim().min(1, "Required").max(200),
    company_name: z.string().max(200),
    cnic: z
      .string()
      .trim()
      .refine((v) => v === "" || /^\d{5}-?\d{7}-?\d$/.test(v), "13 digits, e.g. 42101-1234567-1"),
    ntn: z.string().max(30),
    phone: z.string().max(30),
    email: z.union([z.literal(""), z.email("Invalid email")]),
    address: z.string().max(500),
    trade_specialty: z.string().max(100),
    status: z.enum(["active", "inactive"]),
  })
  .refine((v) => v.type === "individual" || v.company_name.trim() !== "", {
    path: ["company_name"],
    message: "Required for a firm",
  });
type Values = z.infer<typeof schema>;

export function ContractorFormDialog({
  open,
  onClose,
  contractor,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  contractor?: Contractor;
  onSaved?: (c: Contractor) => void;
}) {
  const save = useSaveContractor();
  const form = useForm<Values>({ resolver: zodResolver(schema) });
  useEffect(() => {
    if (open)
      form.reset({
        type: contractor?.type ?? "individual",
        name: contractor?.name ?? "",
        company_name: contractor?.company_name ?? "",
        cnic: contractor?.cnic ?? "",
        ntn: contractor?.ntn ?? "",
        phone: contractor?.phone ?? "",
        email: contractor?.email ?? "",
        address: contractor?.address ?? "",
        trade_specialty: contractor?.trade_specialty ?? "",
        status: contractor?.status ?? "active",
      });
  }, [open, contractor, form]);
  const type = useWatch({ control: form.control, name: "type" });

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      const saved = await save.mutateAsync({
        id: contractor?.id,
        body: {
          type: v.type,
          name: v.name,
          status: v.status,
          company_name: nn(v.company_name),
          cnic: nn(v.cnic),
          ntn: nn(v.ntn),
          phone: nn(v.phone),
          email: nn(v.email),
          address: nn(v.address),
          trade_specialty: nn(v.trade_specialty),
        },
      });
      toast.success(contractor ? "Contractor updated" : "Contractor added");
      onClose();
      onSaved?.(saved);
    } catch (err) {
      handleFormError(form, err, { CNIC_TAKEN: "cnic" });
    }
  });
  const { errors } = form.formState;

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{contractor ? "Edit contractor" : "New contractor"}</DialogTitle>
          <DialogDescription>A thekedar (individual) or a registered firm supplying labour or work.</DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="grid max-h-[70vh] gap-4 overflow-y-auto px-0.5 sm:grid-cols-2" noValidate>
          <FormField label="Type" htmlFor="ct_type">
            <NativeSelect id="ct_type" {...form.register("type")}>
              <option value="individual">Individual (thekedar)</option>
              <option value="firm">Firm</option>
            </NativeSelect>
          </FormField>
          <FormField label="Status" htmlFor="ct_status">
            <NativeSelect id="ct_status" {...form.register("status")}>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </NativeSelect>
          </FormField>
          <FormField label={type === "firm" ? "Contact person" : "Name"} htmlFor="ct_name" error={errors.name?.message}>
            <Input id="ct_name" {...form.register("name")} />
          </FormField>
          <FormField label="Company name" htmlFor="ct_company" error={errors.company_name?.message}>
            <Input id="ct_company" {...form.register("company_name")} />
          </FormField>
          <FormField label="CNIC" htmlFor="ct_cnic" error={errors.cnic?.message}>
            <Input id="ct_cnic" inputMode="numeric" {...form.register("cnic")} />
          </FormField>
          <FormField label="NTN" htmlFor="ct_ntn">
            <Input id="ct_ntn" {...form.register("ntn")} />
          </FormField>
          <FormField label="Phone" htmlFor="ct_phone">
            <Input id="ct_phone" type="tel" {...form.register("phone")} />
          </FormField>
          <FormField label="Email" htmlFor="ct_email" error={errors.email?.message}>
            <Input id="ct_email" type="email" {...form.register("email")} />
          </FormField>
          <FormField label="Specialty" htmlFor="ct_trade" hint="e.g. Masonry, Electrical">
            <Input id="ct_trade" {...form.register("trade_specialty")} />
          </FormField>
          <FormField label="Address" htmlFor="ct_address">
            <Input id="ct_address" {...form.register("address")} />
          </FormField>
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={onClose}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={save.isPending}>
              {save.isPending ? <Loader2 className="animate-spin" /> : null}
              {t("common.save")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
