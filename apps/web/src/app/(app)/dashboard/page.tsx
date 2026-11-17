"use client";

import { Building2, HardHat, ShieldCheck, Users } from "lucide-react";
import Link from "next/link";

import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/lib/auth/store";
import { t } from "@/lib/i18n";

/** Phase 0 placeholder dashboard; real role dashboards arrive in Phase 6 (DSH-01…03). */
export default function DashboardPage() {
  const user = useAuth((s) => s.user)!;
  const isAdmin = user.role === "org_admin";

  const tiles = [
    {
      href: "/settings/organization",
      icon: Building2,
      title: "Organization settings",
      body: "Timezone, pay period, shift times, overtime and attendance rules.",
      show: true,
    },
    {
      href: "/settings/users",
      icon: Users,
      title: "Team",
      body: "Add site managers and viewers. They get a temporary password.",
      show: isAdmin,
    },
  ].filter((x) => x.show);

  return (
    <>
      <PageHeader
        title={`Welcome, ${user.full_name.split(" ")[0]}`}
        description={`${user.organization?.name ?? ""} · ${t(`roles.${user.role}`)}`}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        {tiles.map((tile) => (
          <Link key={tile.href} href={tile.href} className="group">
            <Card className="group-hover:ring-ring/40 h-full transition-shadow">
              <CardHeader>
                <tile.icon className="text-muted-foreground mb-2 size-5" />
                <CardTitle>{tile.title}</CardTitle>
                <CardDescription>{tile.body}</CardDescription>
              </CardHeader>
            </Card>
          </Link>
        ))}
      </div>
      <Card className="mt-6">
        <CardContent className="text-muted-foreground flex items-start gap-3 text-sm">
          <HardHat className="mt-0.5 size-5 shrink-0" />
          <p>
            Projects, workers, attendance, payroll, materials, progress and safety appear here as each
            module is enabled.
          </p>
          <ShieldCheck className="ml-auto hidden size-5 shrink-0 sm:block" />
        </CardContent>
      </Card>
    </>
  );
}
