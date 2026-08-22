import type { StatusShape } from "@/lib/status";

const PATHS: Record<StatusShape, string> = {
  circle: "M5 1.4a3.6 3.6 0 1 0 0 7.2 3.6 3.6 0 0 0 0-7.2Z",
  triangle: "M5 1.2 9.2 8.6H0.8Z",
  diamond: "M5 0.9 9.1 5 5 9.1 0.9 5Z",
  square: "M1.4 1.4h7.2v7.2H1.4Z",
  bar: "M0.8 3.9h8.4v2.2H0.8Z",
};

/**
 * The non-colour half of a status: a distinct silhouette per state, so the
 * scale survives colour-blindness and bright daylight.
 */
export function StatusMark({
  shape,
  color = "currentColor",
  className,
}: {
  shape: StatusShape;
  color?: string;
  className?: string;
}) {
  return (
    <svg
      viewBox="0 0 10 10"
      width="10"
      height="10"
      aria-hidden="true"
      focusable="false"
      className={className}
    >
      <path d={PATHS[shape]} fill={color} />
    </svg>
  );
}
