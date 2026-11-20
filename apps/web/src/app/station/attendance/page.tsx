import type { Metadata } from "next";

import { StationKiosk } from "@/features/cv/station-kiosk";

export const metadata: Metadata = { title: "Attendance station" };

/** Runs on the site laptop. Talks only to the local CV station service, not to the backend. */
export default function AttendanceStationPage() {
  return <StationKiosk />;
}
