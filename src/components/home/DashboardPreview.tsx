import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { StatusMark } from "@/components/ui/StatusMark";
import { HealthTrend } from "@/components/home/HealthTrend";
import { HEALTH, METRICS, STATUS_ROWS } from "@/data/home";
import { STATUS } from "@/lib/status";

export function DashboardPreview() {
  return (
    <section
      id="dashboard"
      className="border-b border-line py-[clamp(52px,7vw,86px)]"
    >
      <Container>
        <SectionHeading
          eyebrow="Management view"
          title="Readings become a status and a next step."
        >
          Building managers are not structural engineers, and they should not
          have to be. Every reading resolves to one of five states, and every
          state comes with something to do and a timeframe to do it in.
        </SectionHeading>

        <div className="overflow-hidden rounded-xl border border-line bg-paper">
          <div className="flex items-center justify-between gap-3 bg-slate px-4.5 py-3 text-secondary text-bone">
            <span>Tower B · Overview</span>
            <span className="reading text-caption text-[#A9BEC8]">
              Live · updated 12s ago
            </span>
          </div>

          <div className="grid gap-6 border-b border-line-soft p-4.5 sm:grid-cols-[auto_1fr] sm:items-center">
            <div>
              <p className="text-caption text-muted">Building health index</p>
              <p className="flex items-baseline gap-2">
                <span className="reading text-metric-lg font-medium">
                  {HEALTH.value}
                </span>
                <span className="text-secondary-sm text-muted">
                  {HEALTH.scaleNote}
                </span>
              </p>
              <p className="reading text-caption text-muted">{HEALTH.trend}</p>
            </div>

            <div>
              <HealthTrend
                history={HEALTH.history}
                forecast={HEALTH.forecast}
              />
              <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-caption text-muted">
                <span className="flex items-center gap-1.5">
                  <span
                    aria-hidden="true"
                    className="h-0.5 w-4 rounded-full bg-blue"
                  />
                  Measured, last 12 months
                </span>
                <span className="flex items-center gap-1.5">
                  <span
                    aria-hidden="true"
                    className="h-0.5 w-4 rounded-full bg-watch"
                  />
                  Projected, if nothing changes
                </span>
              </div>
              <p className="mt-2 max-w-[62ch] text-caption text-muted">
                {HEALTH.projection}
              </p>
            </div>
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
            {STATUS_ROWS.map(({ title, detail, action, status, numeric }) => (
              <li
                key={title}
                className="flex items-start gap-3.5 border-b border-line-soft px-4.5 py-3.5 last:border-b-0"
              >
                <StatusMark
                  shape={STATUS[status].shape}
                  color={STATUS[status].color}
                  className="mt-1.5 flex-none"
                />
                <span className="min-w-0 flex-1">
                  <b className="block text-secondary font-medium">{title}</b>
                  <span
                    className={`block text-caption text-muted ${numeric ? "reading" : ""}`.trim()}
                  >
                    {detail}
                  </span>
                  <span className="mt-1 block text-caption text-blue-text">
                    {action}
                  </span>
                </span>
                <StatusBadge status={status} />
              </li>
            ))}
          </ul>
        </div>

        <p className="mt-4 max-w-[70ch] text-secondary-sm text-muted">
          Offline is grey, not red. A sensor that has lost its connection is a
          maintenance job, and colouring it like a structural risk teaches
          people to ignore red.
        </p>
      </Container>
    </section>
  );
}
