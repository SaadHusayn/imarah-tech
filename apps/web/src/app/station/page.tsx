import { redirect } from "next/navigation";

/** Old URL: the attendance station moved to /station/attendance (D-061). */
export default function StationPage() {
  redirect("/station/attendance");
}
