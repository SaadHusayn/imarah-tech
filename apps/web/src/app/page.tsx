import type { Metadata } from "next";

import { Landing } from "@/features/landing/landing";

export const metadata: Metadata = {
  title: { absolute: "Imarah.Tech — construction site management" },
  description:
    "Workforce, attendance, payroll records, materials, insurance, progress, safety and reports in one app — with face attendance, safety-gear and materials cameras. A final year project at FAST NUCES Karachi.",
};

/** Public landing page. The app itself starts at /dashboard (login if needed). */
export default function Home() {
  return <Landing />;
}
