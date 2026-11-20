import type { Metadata } from "next";

import { SafetyStation } from "@/features/cv/safety-station";

export const metadata: Metadata = { title: "Safety gear station" };

/** Camera inside the site: helmet + vest check (Hadi's model via the local station service). */
export default function SafetyStationPage() {
  return <SafetyStation />;
}
