import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { StatusMark } from "@/components/ui/StatusMark";
import { METRICS, STATUS_ROWS } from "@/data/home";
import { STATUS } from "@/lib/status";

export function DashboardPreview() {
  return (
    <section
      id="dashboard"
      className="border-b border-line py-[clamp(52px,7vw,86px)]"
    >
      <Container>
        <SectionHeading
          eyebrow="Admin view"
          title="Readings become a status, not a spreadsheet."
        >
          Building managers are not structural engineers. Every reading resolves
          to one of five states, and every state comes with a recommended action
          and a timeframe.
        </SectionHeading>

        <div className="overflow-hidden rounded-xl border border-line bg-paper">
          <div className="flex items-center justify-between gap-3 bg-slate px-4.5 py-3 text-secondary text-bone">
            <span>Tower B · Overview</span>
            <span className="reading text-caption text-[#A9BEC8]">
              Live · updated 12s ago
            </span>
          </div>

          <div className="grid gap-px bg-line-soft [grid-template-columns:repeat(auto-fit,minmax(130px,1fr))]">
            {METRICS.map(({ label, value }) => (
              <div key={label} className="bg-paper px-4.5 py-4">
                <span className="block text-caption text-muted">{label}</span>
                <strong className="reading mt-0.5 block text-metric font-medium tracking-[-0.01em]">
                  {value}
                </strong>
              </div>
            ))}
          </div>

          <ul className="border-t border-line-soft">
            {STATUS_ROWS.map(({ title, detail, status, numeric }) => (
              <li
                key={title}
                className="flex items-center gap-3.5 border-b border-line-soft px-4.5 py-3.5 last:border-b-0"
              >
                <StatusMark
                  shape={STATUS[status].shape}
                  color={STATUS[status].color}
                  className="flex-none"
                />
                <span className="min-w-0 flex-1">
                  <b className="block text-secondary font-medium">{title}</b>
                  <span
                    className={`block text-caption text-muted ${numeric ? "reading" : ""}`.trim()}
                  >
                    {detail}
                  </span>
                </span>
                <StatusBadge status={status} />
              </li>
            ))}
          </ul>
        </div>

        <p className="mt-4 text-secondary-sm text-muted">
          Offline is grey, not red. A dead sensor is a maintenance job; colouring
          it like a structural risk teaches people to ignore red.
        </p>
      </Container>
    </section>
  );
}
