import { Badge } from "@/components/ui/badge";
import { statusVariant } from "@/lib/labels";

export function StatusBadge({ status, labels }: { status: string; labels: Record<string, string> }) {
  return <Badge variant={statusVariant(status)}>{labels[status] ?? status}</Badge>;
}

/** Label/value pair for detail panels. */
export function DetailRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[minmax(7rem,40%)_1fr] gap-2 py-1.5 text-sm">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0 break-words">{children ?? "—"}</dd>
    </div>
  );
}
