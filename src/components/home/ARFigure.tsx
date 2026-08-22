const label = {
  fontFamily: "var(--ui)",
  fontSize: 6.5,
  fontVariantNumeric: "tabular-nums slashed-zero",
} as const;

/** A phone held up to a column, with the readings pinned where they belong. */
export function ARFigure() {
  return (
    <svg
      viewBox="0 0 260 190"
      role="img"
      aria-label="A phone held up to a column. On screen, a pin sits on a crack and shows its current width, and a laser distance line is measured across the room."
      className="h-auto w-full max-w-[380px]"
    >
      {/* the room behind the phone */}
      <rect
        x={8}
        y={8}
        width={244}
        height={174}
        rx={10}
        fill="var(--bone)"
        stroke="var(--line)"
      />
      <line
        x1={8}
        y1={150}
        x2={252}
        y2={150}
        stroke="var(--slate)"
        strokeWidth={0.6}
        opacity={0.3}
      />
      <rect
        x={168}
        y={26}
        width={46}
        height={124}
        fill="var(--paper)"
        stroke="var(--slate)"
        strokeWidth={0.8}
        opacity={0.55}
      />
      <path
        d="M180 62 L188 78 L182 92 L190 108"
        fill="none"
        stroke="var(--watch)"
        strokeWidth={1.2}
      />

      {/* laser distance across the room */}
      <line
        x1={92}
        y1={124}
        x2={168}
        y2={124}
        stroke="var(--blue)"
        strokeWidth={1}
        strokeDasharray="3 3"
      />
      <text x={104} y={119} fill="var(--muted)" style={label}>
        2.61 m
      </text>

      {/* the phone */}
      <rect
        x={24}
        y={40}
        width={72}
        height={128}
        rx={10}
        fill="var(--paper)"
        stroke="var(--slate)"
        strokeWidth={1.2}
      />
      <rect
        x={31}
        y={52}
        width={58}
        height={104}
        rx={5}
        fill="var(--ice)"
        opacity={0.45}
      />
      <rect x={52} y={45} width={16} height={2.5} rx={1.2} fill="var(--line)" />

      {/* what the screen shows: the same column, with its pin */}
      <rect
        x={58}
        y={62}
        width={22}
        height={86}
        fill="var(--paper)"
        stroke="var(--slate)"
        strokeWidth={0.7}
        opacity={0.7}
      />
      <path
        d="M63 84 L68 94 L64 102 L69 112"
        fill="none"
        stroke="var(--watch)"
        strokeWidth={1}
      />
      <circle cx={66} cy={94} r={7} fill="var(--watch)" opacity={0.18} />
      <circle cx={66} cy={94} r={3} fill="var(--watch)" />

      <rect
        x={33}
        y={64}
        width={54}
        height={14}
        rx={4}
        fill="var(--paper)"
        stroke="var(--line)"
      />
      <text x={60} y={73.5} textAnchor="middle" fill="var(--ink)" style={label}>
        CW-07 0.41 mm
      </text>

      <rect
        x={33}
        y={134}
        width={54}
        height={14}
        rx={4}
        fill="#F9EDD5"
        stroke="#F0DDBC"
      />
      <text x={60} y={143.5} textAnchor="middle" fill="#6B4A08" style={label}>
        Watch +0.06 mm
      </text>
    </svg>
  );
}
