"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { PageSpinner } from "@/components/route-params";
import { StatusBadge } from "@/components/status-badge";
import { useProject } from "@/features/projects/api";
import { useAuth } from "@/lib/auth/store";
import { formatDate } from "@/lib/format";
import { PROJECT_STATUS } from "@/lib/labels";
import { cn } from "@/lib/utils";

export function ProjectShell({
  projectId,
  children,
}: {
  projectId: string;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const role = useAuth((s) => s.user?.role);
  const { data: project, isLoading, error } = useProject(projectId);

  if (isLoading) return <PageSpinner />;
  if (error || !project) {
    return (
      <div className="py-16 text-center">
        <p className="font-medium">Project not found</p>
        <Link
          href="/projects"
          className="text-muted-foreground text-sm underline"
        >
          Back to projects
        </Link>
      </div>
    );
  }

  const base = `/projects/${projectId}`;
  const tabs = [
    { href: base, label: "Overview", show: true },
    { href: `${base}/attendance`, label: "Attendance", show: true },
    { href: `${base}/workers`, label: "Workers", show: true },
    { href: `${base}/payroll`, label: "Payroll", show: role !== "viewer" },
    { href: `${base}/materials`, label: "Materials", show: true },
    { href: `${base}/plan`, label: "Progress", show: true },
    { href: `${base}/reports`, label: "Daily reports", show: true },
    { href: `${base}/safety`, label: "Safety", show: true },
    { href: `${base}/insurance`, label: "Insurance", show: true },
    { href: `${base}/contracts`, label: "Contracts", show: role !== "viewer" },
    {
      href: `${base}/settings`,
      label: "Settings",
      show: role === "org_admin" || role === "site_manager",
    },
  ].filter((t) => t.show);

  return (
    <>
      <div className="mb-4">
        <Link
          href="/projects"
          className="text-muted-foreground hover:text-foreground mb-2 inline-flex items-center gap-1 text-sm"
        >
          <ArrowLeft className="size-4" /> Projects
        </Link>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
            {project.name}
          </h1>
          <StatusBadge status={project.status} labels={PROJECT_STATUS} />
        </div>
        <p className="text-muted-foreground mt-1 text-sm">
          <span className="font-mono">{project.code}</span>
          {project.client_name ? ` · ${project.client_name}` : ""} ·{" "}
          {formatDate(project.start_date)} →{" "}
          {formatDate(project.expected_end_date)}
        </p>
      </div>
      <nav
        className="-mx-4 mb-6 flex gap-1 overflow-x-auto border-b px-4 sm:mx-0 sm:px-0"
        aria-label="Project sections"
      >
        {tabs.map((t) => {
          const active =
            t.href === base ? pathname === base : pathname.startsWith(t.href);
          return (
            <Link
              key={t.href}
              href={t.href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "-mb-px border-b-2 px-3 py-2 text-sm whitespace-nowrap transition-colors",
                active
                  ? "border-primary text-foreground font-medium"
                  : "text-muted-foreground hover:text-foreground border-transparent",
              )}
            >
              {t.label}
            </Link>
          );
        })}
      </nav>
      {children}
    </>
  );
}
