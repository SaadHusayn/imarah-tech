import { HARDWARE } from "@/data/home";

const PHASE_CELL: Record<string, string> = {
  "1": "text-blue-text",
  "2": "text-bronze-text",
};

export function HardwareTable() {
  return (
    <div className="mt-9 overflow-hidden rounded-xl border border-line bg-paper">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line-soft px-4.5 py-3">
        <h3 className="text-card">Hardware to be acquired</h3>
        <p className="text-caption text-muted">
          Chosen from low-cost parts already validated in the literature
        </p>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[540px] border-collapse text-left">
          <thead>
            <tr className="border-b border-line-soft">
              <th
                scope="col"
                className="px-4.5 py-2.5 text-eyebrow font-medium uppercase tracking-[0.09em] text-muted"
              >
                Device
              </th>
              <th
                scope="col"
                className="px-4.5 py-2.5 text-eyebrow font-medium uppercase tracking-[0.09em] text-muted"
              >
                Role in the system
              </th>
              <th
                scope="col"
                className="px-4.5 py-2.5 text-right text-eyebrow font-medium uppercase tracking-[0.09em] text-muted"
              >
                Phase
              </th>
            </tr>
          </thead>
          <tbody>
            {HARDWARE.map(({ device, role, phase }) => (
              <tr key={device} className="border-b border-line-soft last:border-b-0">
                <th
                  scope="row"
                  className="px-4.5 py-3 text-secondary font-medium"
                >
                  {device}
                </th>
                <td className="px-4.5 py-3 text-secondary-sm text-muted">
                  {role}
                </td>
                <td
                  className={`numeric px-4.5 py-3 text-right text-secondary-sm whitespace-nowrap ${PHASE_CELL[phase] ?? "text-muted"}`}
                >
                  {phase}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
