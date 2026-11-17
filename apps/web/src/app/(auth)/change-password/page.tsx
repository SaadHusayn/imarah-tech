"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { FormField } from "@/components/form-field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, errorMessage, unwrap } from "@/lib/api/client";
import { applyTokenResponse, refreshSession } from "@/lib/auth/session";
import { useAuth } from "@/lib/auth/store";
import { t } from "@/lib/i18n";
import { passwordSchema } from "@/lib/validation";

const schema = z
  .object({
    current_password: z.string().min(1, "Enter your current password"),
    new_password: passwordSchema,
    confirm: z.string(),
  })
  .refine((v) => v.new_password === v.confirm, { path: ["confirm"], message: "Passwords don't match" })
  .refine((v) => v.new_password !== v.current_password, {
    path: ["new_password"],
    message: "Choose a different password",
  });
type Values = z.infer<typeof schema>;

export default function ChangePasswordPage() {
  const router = useRouter();
  const status = useAuth((s) => s.status);
  const mustChange = useAuth((s) => s.user?.must_change_password ?? false);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { current_password: "", new_password: "", confirm: "" },
  });

  useEffect(() => {
    if (status === "unknown") void refreshSession();
    if (status === "anonymous") router.replace("/login");
  }, [status, router]);

  const onSubmit = form.handleSubmit(async ({ current_password, new_password }) => {
    setError(null);
    try {
      const body = unwrap(
        await api.POST("/api/v1/auth/change-password", { body: { current_password, new_password } }),
      );
      applyTokenResponse(body);
      router.replace("/dashboard");
    } catch (err) {
      setError(errorMessage(err));
    }
  });

  if (status !== "authenticated") {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="text-muted-foreground size-6 animate-spin" />
      </div>
    );
  }

  const { errors, isSubmitting } = form.formState;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t("auth.changePassword")}</CardTitle>
        <CardDescription>{mustChange ? t("auth.mustChange") : t("auth.passwordRules")}</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="grid gap-4" noValidate>
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          <FormField label={t("auth.currentPassword")} htmlFor="current_password" error={errors.current_password?.message}>
            <Input
              id="current_password"
              type="password"
              autoComplete="current-password"
              aria-invalid={!!errors.current_password}
              {...form.register("current_password")}
            />
          </FormField>
          <FormField
            label={t("auth.newPassword")}
            htmlFor="new_password"
            error={errors.new_password?.message}
            hint={t("auth.passwordRules")}
          >
            <Input
              id="new_password"
              type="password"
              autoComplete="new-password"
              aria-invalid={!!errors.new_password}
              {...form.register("new_password")}
            />
          </FormField>
          <FormField label={t("auth.confirmPassword")} htmlFor="confirm" error={errors.confirm?.message}>
            <Input id="confirm" type="password" autoComplete="new-password" aria-invalid={!!errors.confirm} {...form.register("confirm")} />
          </FormField>
          <div className="flex gap-2">
            {!mustChange ? (
              <Button type="button" variant="outline" className="h-9 flex-1" onClick={() => router.back()}>
                {t("common.cancel")}
              </Button>
            ) : null}
            <Button type="submit" className="h-9 flex-1" disabled={isSubmitting}>
              {isSubmitting ? <Loader2 className="animate-spin" /> : null}
              {t("auth.changePassword")}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
