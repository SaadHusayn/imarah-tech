export function Wordmark({ className = "" }: { className?: string }) {
  return (
    <span
      className={`flex items-center gap-2.5 font-display text-card-lg font-bold tracking-[0.01em] ${className}`.trim()}
    >
      <span
        aria-hidden="true"
        className="block size-[11px] rounded-full border-2 border-ice"
      />
      Structura
    </span>
  );
}
