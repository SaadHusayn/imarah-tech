const STAGES = [
  { x: 4, label: "Sensor nodes", sub: "ESP32, ESP32-CAM" },
  { x: 272, label: "Site gateway", sub: "Raspberry Pi" },
  { x: 540, label: "Cloud", sub: "History and analysis" },
  { x: 808, label: "Web and mobile", sub: "Staff and residents" },
];

const LINKS = [
  { x: 202, label: "local network" },
  { x: 470, label: "cloud upload" },
  { x: 738, label: "app API" },
];

const BOX_W = 188;
const BOX_H = 58;

/** The four hops a reading makes, from the wall to somebody's phone. */
export function SignalChain() {
  return (
    <div className="-mx-(--gut) mb-9 overflow-x-auto px-(--gut) pb-1">
      <svg
        viewBox="0 0 1000 96"
        role="img"
        aria-label="A reading travels from the sensor nodes to the site gateway, then to the cloud database, then to the web and mobile apps."
        className="h-24 w-[1000px] max-w-none"
      >
        {LINKS.map(({ x, label }) => (
          <g key={x}>
            <line
              x1={x}
              y1={38}
              x2={x + 56}
              y2={38}
              stroke="var(--blue)"
              strokeWidth={1.2}
              strokeDasharray="3 3"
            />
            <path
              d={`M${x + 56} 34.5 L${x + 62} 38 L${x + 56} 41.5 Z`}
              fill="var(--blue)"
            />
            <text
              x={x + 33}
              y={62}
              textAnchor="middle"
              fill="var(--muted)"
              style={{ fontFamily: "var(--ui)", fontSize: 10 }}
            >
              {label}
            </text>
          </g>
        ))}

        {STAGES.map(({ x, label, sub }) => (
          <g key={label}>
            <rect
              x={x}
              y={38 - BOX_H / 2}
              width={BOX_W}
              height={BOX_H}
              rx={9}
              fill="var(--paper)"
              stroke="var(--line)"
            />
            <circle cx={x + 18} cy={38} r={5} fill="var(--ice)" />
            <circle cx={x + 18} cy={38} r={2.2} fill="var(--blue)" />
            <text
              x={x + 32}
              y={35}
              fill="var(--ink)"
              style={{ fontFamily: "var(--display)", fontWeight: 700, fontSize: 15 }}
            >
              {label}
            </text>
            <text
              x={x + 32}
              y={49}
              fill="var(--muted)"
              style={{ fontFamily: "var(--ui)", fontSize: 11 }}
            >
              {sub}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
