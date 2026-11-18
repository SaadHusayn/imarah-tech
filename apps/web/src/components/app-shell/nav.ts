import {
  Boxes,
  Building,
  Building2,
  FileBarChart,
  HardHat,
  Handshake,
  LayoutDashboard,
  MonitorSmartphone,
  ShieldCheck,
  Users,
  type LucideIcon,
} from "lucide-react";

import type { Role } from "@/lib/auth/store";

export type NavItem = {
  href: string;
  label: string;
  icon: LucideIcon;
  roles?: Role[]; // undefined = every org role
};

export type NavSection = { title?: string; items: NavItem[] };

/** Role-aware navigation. Sections grow as phases land (projects, workers, …). */
export const NAV: NavSection[] = [
  {
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/projects", label: "Projects", icon: Building },
      { href: "/workers", label: "Workers", icon: HardHat },
      {
        href: "/contractors",
        label: "Contractors",
        icon: Handshake,
        roles: ["org_admin", "site_manager", "contractor"],
      },
      { href: "/materials", label: "Materials", icon: Boxes },
      { href: "/insurance", label: "Insurance", icon: ShieldCheck },
      { href: "/reports", label: "Reports", icon: FileBarChart },
    ],
  },
  {
    title: "Settings",
    items: [
      {
        href: "/settings/organization",
        label: "Organization",
        icon: Building2,
      },
      {
        href: "/settings/users",
        label: "Users",
        icon: Users,
        roles: ["org_admin"],
      },
      {
        href: "/settings/cv-devices",
        label: "CV devices",
        icon: MonitorSmartphone,
        roles: ["org_admin"],
      },
    ],
  },
];

export function visibleNav(role: Role | undefined): NavSection[] {
  return NAV.map((s) => ({
    ...s,
    items: s.items.filter((i) => !i.roles || (role && i.roles.includes(role))),
  })).filter((s) => s.items.length > 0);
}
