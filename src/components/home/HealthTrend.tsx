const W = 600;
const H = 84;
const MIN = 60;
const MAX = 100;

/**
 * Twelve months of health index, plus the dashed line showing where the
 * current trend lands if nothing is done about it.
 */
export function HealthTrend({
  history,
  forecast,
}: {
  history: number[];
  forecast: number[];
}) {
  const total = history.length + forecast.length - 1;
  const x = (i: number) => (i / (total - 1)) * (W - 2) + 1;
  const y = (v: number) => H - ((v - MIN) / (MAX - MIN)) * (H - 10) - 5;
  const path = (values: number[], offset = 0) =>
    values
      .map((v, i) => `${i === 0 ? "M" : "L"}${x(i + offset)} ${y(v)}`)
      .join(" ");

  const last = history.length - 1;

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Health index over the last ${history.length} months, falling from ${history[0]} to ${history[last]}, with the current trend projected to ${forecast[forecast.length - 1]}.`}
      className="h-auto w-full"
    >
      {[100, 80, 60].map((v) => (
        <line
          key={v}
          x1={0}
          y1={y(v)}
          x2={W}
          y2={y(v)}
          stroke="var(--line-soft)"
          strokeWidth={1}
        />
      ))}
      <line
        x1={x(history.length - 1)}
        y1={0}
        x2={x(history.length - 1)}
        y2={H}
        stroke="var(--line)"
        strokeWidth={1}
        strokeDasharray="2 3"
      />
      <path
        d={path(history)}
        fill="none"
        stroke="var(--blue)"
        strokeWidth={1.6}
        strokeLinejoin="round"
      />
      <path
        d={path(forecast, last)}
        fill="none"
        stroke="var(--watch)"
        strokeWidth={1.4}
        strokeDasharray="4 3"
      />
      <circle cx={x(last)} cy={y(history[last])} r={3} fill="var(--blue)" />
    </svg>
  );
}
