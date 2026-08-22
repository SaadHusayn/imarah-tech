const HATCH_X = [24, 48, 72, 96, 120, 144, 168, 192, 216, 240, 264];
const FLOOR_Y = [86, 126, 166, 206, 246, 286, 326];
const FLOOR_TICKS = [
  { label: "8F", y: 70 },
  { label: "6F", y: 150 },
  { label: "4F", y: 230 },
  { label: "2F", y: 310 },
];
const NODES = [
  { cx: 92, cy: 66 },
  { cx: 208, cy: 66 },
  { cx: 92, cy: 146 },
  { cx: 208, cy: 186 },
  { cx: 92, cy: 226 },
  { cx: 208, cy: 266 },
  { cx: 92, cy: 306 },
  { cx: 208, cy: 346 },
];

const TRACE =
  "M20 392 L48 390 L76 387 L104 388 L132 383 L160 384 L188 378 L216 374 L244 369 L272 362";

const tick = {
  fontFamily: "var(--ui)",
  fontSize: 8.5,
  fill: "var(--muted)",
  fontVariantNumeric: "tabular-nums slashed-zero",
} as const;

/** Schematic section of the test structure, with sensor nodes marked. */
export function ElevationFigure() {
  return (
    <figure className="m-0">
      <svg
        viewBox="0 0 300 400"
        role="img"
        aria-labelledby="elev-title elev-desc"
        className="block h-auto max-h-[440px] w-full"
      >
        <title id="elev-title">Building section with sensor placements</title>
        <desc id="elev-desc">
          A schematic elevation of an eight-storey structure. Blue markers show
          sensor nodes on each floor; one marker on the north facade is
          highlighted amber to indicate a watch-level strain reading.
        </desc>

        {/* ground */}
        <g stroke="var(--slate)" strokeWidth={0.5} opacity={0.22}>
          <line x1={20} y1={366} x2={280} y2={366} />
          {HATCH_X.map((x) => (
            <line key={x} x1={x} y1={366} x2={x - 10} y2={376} />
          ))}
        </g>

        {/* shell and floor plates */}
        <rect
          x={66}
          y={46}
          width={168}
          height={320}
          fill="none"
          stroke="var(--slate)"
          strokeWidth={1.1}
          opacity={0.55}
        />
        <g stroke="var(--slate)" strokeWidth={0.6} opacity={0.3}>
          {FLOOR_Y.map((y) => (
            <line key={y} x1={66} y1={y} x2={234} y2={y} />
          ))}
          <line x1={150} y1={46} x2={150} y2={366} strokeDasharray="3 4" />
        </g>

        {FLOOR_TICKS.map(({ label, y }) => (
          <text key={label} x={56} y={y} textAnchor="end" style={tick}>
            {label}
          </text>
        ))}

        {NODES.map(({ cx, cy }) => (
          <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={3} fill="var(--blue)" />
        ))}

        {/* the one node at watch level */}
        <circle
          className="elev-pulse"
          cx={208}
          cy={106}
          r={5}
          fill="none"
          stroke="var(--watch)"
          strokeWidth={1.4}
          style={{ transformOrigin: "center", transformBox: "fill-box" }}
        />
        <circle cx={208} cy={106} r={3.4} fill="var(--watch)" />
        <line
          x1={213}
          y1={106}
          x2={252}
          y2={106}
          stroke="var(--watch)"
          strokeWidth={0.7}
        />
        <text x={256} y={103} style={{ ...tick, fill: "#6B4A08" }}>
          SG-07
        </text>
        <text x={256} y={114} style={tick}>
          412 µε
        </text>

        <path
          className="elev-trace"
          d={TRACE}
          fill="none"
          stroke="var(--blue)"
          strokeWidth={1.3}
        />
      </svg>

      <figcaption className="mt-2.5 text-center text-eyebrow uppercase tracking-[0.13em] text-muted">
        Tower B · north–south section
      </figcaption>
    </figure>
  );
}
