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
import { api, errorMessage, unwrap } from "@/lib/api/client";
import { applyTokenResponse } from "@/lib/auth/session";
import { t } from "@/lib/i18n";

const schema = z.object({
  email: z.email("Enter a valid email"),
  password: z.string().min(1, "Enter your password"),
});
type Values = z.infer<typeof schema>;

/** Only allow same-site relative redirects (prevents open redirect via ?next=). */
function safeNext(): string {
  const next = new URLSearchParams(window.location.search).get("next");
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard";
}

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { email: "", password: "" } });

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      const body = unwrap(await api.POST("/api/v1/auth/login", { body: values }));
      applyTokenResponse(body);
      router.replace(body.user.must_change_password ? "/change-password" : safeNext());
    } catch (err) {
      setError(errorMessage(err));
    }
  });

  const { errors, isSubmitting } = form.formState;

  return (
    <GuestOnly>
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">{t("auth.login")}</CardTitle>
          <CardDescription>Use the account your company admin gave you.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="grid gap-4" noValidate>
            {error ? (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            ) : null}
            <FormField label={t("auth.email")} htmlFor="email" error={errors.email?.message}>
              <Input id="email" type="email" autoComplete="email" aria-invalid={!!errors.email} {...form.register("email")} />
            </FormField>
            <FormField label={t("auth.password")} htmlFor="password" error={errors.password?.message}>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                aria-invalid={!!errors.password}
                {...form.register("password")}
              />
            </FormField>
            <Button type="submit" className="h-9 w-full" disabled={isSubmitting}>
              {isSubmitting ? <Loader2 className="animate-spin" /> : null}
              {t("auth.login")}
            </Button>
          </form>
          <p className="text-muted-foreground mt-6 text-center text-sm">
            {t("auth.noAccount")}{" "}
            <Link href="/signup" className="text-foreground font-medium underline-offset-4 hover:underline">
              {t("auth.signup")}
            </Link>
          </p>
        </CardContent>
      </Card>
    </GuestOnly>
  );
}
