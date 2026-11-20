import type { Metadata } from "next";

import { MaterialsStation } from "@/features/cv/materials-station";

export const metadata: Metadata = { title: "Materials station" };

/** Camera on the storage area: zones, item counts, suggested consumptions. */
export default function MaterialsStationPage() {
  return <MaterialsStation />;
}
