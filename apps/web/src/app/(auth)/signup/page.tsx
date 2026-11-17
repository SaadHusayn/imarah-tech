"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { GuestOnly } from "@/components/auth-guard";
import { FormField } from "@/components/form-field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ApiError, api, errorMessage, unwrap } from "@/lib/api/client";
import { applyTokenResponse } from "@/lib/auth/session";
import { t } from "@/lib/i18n";
import { passwordSchema } from "@/lib/validation";

const schema = z.object({
  company_name: z.string().trim().min(1, "Enter your company name").max(200),
  full_name: z.string().trim().min(1, "Enter your name").max(200),
  email: z.email("Enter a valid email"),
  password: passwordSchema,
});
type Values = z.infer<typeof schema>;

export default function SignupPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { company_name: "", full_name: "", email: "", password: "" },
  });

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      const body = unwrap(await api.POST("/api/v1/auth/signup", { body: values }));
      applyTokenResponse(body);
      router.replace("/dashboard");
    } catch (err) {
      if (err instanceof ApiError) {
        for (const [field, msg] of Object.entries(err.fieldErrors())) {
          if (field in values) form.setError(field as keyof Values, { message: msg });
        }
      }
      setError(errorMessage(err));
    }
  });

  const { errors, isSubmitting } = form.formState;

  return (
    <GuestOnly>
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Register your company</CardTitle>
          <CardDescription>You&apos;ll be the administrator. Add your team after signing up.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="grid gap-4" noValidate>
            {error ? (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            ) : null}
            <FormField label={t("auth.companyName")} htmlFor="company_name" error={errors.company_name?.message}>
              <Input id="company_name" autoComplete="organization" aria-invalid={!!errors.company_name} {...form.register("company_name")} />
            </FormField>
            <FormField label={t("auth.fullName")} htmlFor="full_name" error={errors.full_name?.message}>
              <Input id="full_name" autoComplete="name" aria-invalid={!!errors.full_name} {...form.register("full_name")} />
            </FormField>
            <FormField label={t("auth.email")} htmlFor="email" error={errors.email?.message}>
              <Input id="email" type="email" autoComplete="email" aria-invalid={!!errors.email} {...form.register("email")} />
            </FormField>
            <FormField
              label={t("auth.password")}
              htmlFor="password"
              error={errors.password?.message}
              hint={t("auth.passwordRules")}
            >
              <Input
                id="password"
                type="password"
                autoComplete="new-password"
                aria-invalid={!!errors.password}
                {...form.register("password")}
              />
            </FormField>
            <Button type="submit" className="h-9 w-full" disabled={isSubmitting}>
              {isSubmitting ? <Loader2 className="animate-spin" /> : null}
              {t("auth.signup")}
            </Button>
          </form>
          <p className="text-muted-foreground mt-6 text-center text-sm">
            {t("auth.haveAccount")}{" "}
            <Link href="/login" className="text-foreground font-medium underline-offset-4 hover:underline">
              {t("auth.login")}
            </Link>
          </p>
        </CardContent>
      </Card>
    </GuestOnly>
  );
}
