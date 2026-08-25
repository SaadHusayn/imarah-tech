const CY = 116;
const BLOCK_W = 36;

const ENCODER = [
  { x: 96, h: 108, filters: "64" },
  { x: 152, h: 78, filters: "128" },
  { x: 208, h: 52, filters: "256" },
];

const DECODER = [
  { x: 336, h: 52, filters: "256" },
  { x: 392, h: 78, filters: "128" },
  { x: 448, h: 108, filters: "64" },
];

const small = {
  fontFamily: "var(--ui)",
  fontSize: 9,
  fontVariantNumeric: "tabular-nums slashed-zero",
} as const;

const caption = {
  fontFamily: "var(--ui)",
  fontSize: 9.5,
  letterSpacing: "0.08em",
} as const;

/** Encoder, bottleneck, decoder, with the skip connections drawn across. */
export function CrackModelFigure() {
  return (
    <div className="-mx-(--gut) overflow-x-auto px-(--gut) pb-1 [&>svg]:mx-auto">
      <svg
        viewBox="0 0 620 200"
        role="img"
        aria-label="An encoder and decoder segmentation network. A 224 by 224 camera patch passes through convolutional blocks of 64, 128 and 256 filters, a 512 filter bottleneck, then a mirrored decoder, with skip connections joining each encoder block to its matching decoder block. The output is a binary crack mask, converted to millimetres by the LiDAR distance."
        className="h-auto w-[620px] max-w-none"
      >
        {/* skip connections */}
        {ENCODER.map((block, i) => {
          const partner = DECODER[DECODER.length - 1 - i];
          const top = CY - block.h / 2 - 8;
          return (
            <g key={`skip-${block.x}`}>
              <path
                d={`M${block.x + BLOCK_W / 2} ${CY - block.h / 2} C ${block.x + 60} ${top - 22}, ${partner.x - 24} ${top - 22}, ${partner.x + BLOCK_W / 2} ${CY - partner.h / 2}`}
                fill="none"
                stroke="var(--bronze)"
                strokeWidth={1}
                strokeDasharray="4 3"
              />
            </g>
          );
        })}
        <text x={272} y={24} textAnchor="middle" fill="var(--bronze-text)" style={caption}>
          SKIP CONNECTIONS
        </text>

        {/* input patch */}
        <rect
          x={12}
          y={CY - 30}
          width={60}
          height={60}
          rx={4}
          fill="var(--paper)"
          stroke="var(--line)"
        />
        <path
          d="M28 100 L40 114 L33 126 L46 140"
          fill="none"
          stroke="var(--muted)"
          strokeWidth={1.2}
        />
        <text x={42} y={CY + 46} textAnchor="middle" fill="var(--muted)" style={small}>
          224 × 224 patch
        </text>

        {/* encoder, bottleneck, decoder */}
        {[...ENCODER, ...DECODER].map(({ x, h, filters }, i) => (
          <g key={`${x}-${i}`}>
            <rect
              x={x}
              y={CY - h / 2}
              width={BLOCK_W}
              height={h}
              rx={3}
              fill="var(--ice)"
              opacity={0.55}
              stroke="var(--blue)"
              strokeWidth={0.8}
            />
            <text
              x={x + BLOCK_W / 2}
              y={CY + h / 2 + 14}
              textAnchor="middle"
              fill="var(--muted)"
              style={small}
            >
              {filters}
            </text>
          </g>
        ))}

        <rect
          x={264}
          y={CY - 18}
          width={44}
          height={36}
          rx={3}
          fill="var(--blue)"
          opacity={0.85}
        />
        <text x={286} y={CY + 32} textAnchor="middle" fill="var(--muted)" style={small}>
          512
        </text>

        {/* output mask */}
        <rect
          x={508}
          y={CY - 30}
          width={60}
          height={60}
          rx={4}
          fill="var(--slate)"
        />
        <path
          d="M524 100 L536 114 L529 126 L542 140"
          fill="none"
          stroke="var(--bone)"
          strokeWidth={1.6}
        />
        <text x={538} y={CY + 46} textAnchor="middle" fill="var(--muted)" style={small}>
          binary mask
        </text>

        <text x={42} y={CY - 44} textAnchor="middle" fill="var(--muted)" style={caption}>
          INPUT
        </text>
        <text x={538} y={CY - 44} textAnchor="middle" fill="var(--muted)" style={caption}>
          OUTPUT
        </text>
      </svg>
    </div>
  );
}
