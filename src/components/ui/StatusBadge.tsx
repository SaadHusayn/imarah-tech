import { StatusMark } from "@/components/ui/StatusMark";
import { STATUS, type Status } from "@/lib/status";

export function StatusBadge({ status }: { status: Status }) {
  const { label, badge, shape } = STATUS[status];

  return (
    <span
      className={`inline-flex flex-none items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-caption font-medium ${badge}`}
    >
      <StatusMark shape={shape} />
      {label}
    </span>
  );
}
