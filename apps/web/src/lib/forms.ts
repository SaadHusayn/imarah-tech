import type { FieldValues, Path, UseFormReturn } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { ApiError, errorMessage } from "@/lib/api/client";

/** "" → null for optional fields (API uses null for "not set"). */
export function nn(v: string | null | undefined): string | null {
  const t = (v ?? "").trim();
  return t === "" ? null : t;
}

/** Decimal as string, e.g. money "25000" / "25000.50". */
export const decimalString = (label: string, { min = 0, allowZero = true } = {}) =>
  z
    .string()
    .trim()
    .min(1, `${label} is required`)
    .refine((v) => /^\d+(\.\d{1,2})?$/.test(v), "Up to 2 decimal places")
    .refine((v) => (allowZero ? Number(v) >= min : Number(v) > min), allowZero ? `Must be ≥ ${min}` : `Must be > ${min}`);

/** CNIC: 13 digits with or without dashes (server normalises). */
export const cnicSchema = z
  .string()
  .trim()
  .refine((v) => /^\d{5}-?\d{7}-?\d$/.test(v), "13 digits, e.g. 42101-1234567-1");

/** Map API 422 field errors / known conflict codes onto form fields, toast the rest. */
export function handleFormError<T extends FieldValues>(
  form: UseFormReturn<T>,
  err: unknown,
  codeToField: Record<string, Path<T>> = {},
) {
  if (err instanceof ApiError) {
    const field = codeToField[err.code];
    if (field) {
      form.setError(field, { message: err.message });
      return;
    }
    const fieldErrors = err.fieldErrors();
    let mapped = false;
    for (const [name, msg] of Object.entries(fieldErrors)) {
      if (name in form.getValues()) {
        form.setError(name as Path<T>, { message: msg });
        mapped = true;
      }
    }
    if (mapped) return;
  }
  toast.error(errorMessage(err));
}

export function todayISO(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
