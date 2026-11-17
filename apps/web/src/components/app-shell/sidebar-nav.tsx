"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { visibleNav } from "@/components/app-shell/nav";
import { useAuth } from "@/lib/auth/store";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export function Brand() {
  const org = useAuth((s) => s.user?.organization);
  return (
    <Link href="/dashboard" className="flex min-w-0 items-center gap-2 px-2">
      {org?.logo_url ? (
        // eslint-disable-next-line @next/next/no-img-element -- presigned, short-lived URL
        <img src={org.logo_url} alt="" className="size-7 rounded object-contain" />
      ) : (
        <Image src="/icons/icon-192.png" alt="" width={28} height={28} className="rounded" />
      )}
      <div className="min-w-0 leading-tight">
        <p className="truncate text-sm font-semibold">{org?.name ?? t("app.name")}</p>
        <p className="text-muted-foreground truncate text-xs">{t("app.name")}</p>
      </div>
    </Link>
  );
}

export function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const role = useAuth((s) => s.user?.role);
  return (
    <nav className="flex flex-col gap-4" aria-label="Main">
      {visibleNav(role).map((section, i) => (
        <div key={section.title ?? i} className="flex flex-col gap-0.5">
          {section.title ? (
            <p className="text-muted-foreground px-2 pb-1 text-xs font-medium tracking-wide uppercase">
              {section.title}
            </p>
          ) : null}
          {section.items.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onNavigate}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center gap-2.5 rounded-lg px-2 py-2 text-sm transition-colors",
                  active
                    ? "bg-accent text-accent-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/60 hover:text-foreground",
                )}
              >
                <item.icon className="size-4 shrink-0" />
                {item.label}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );
}
