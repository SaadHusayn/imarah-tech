export function Wordmark({ className = "" }: { className?: string }) {
  return (
    <span
      className={`inline-block font-display text-card-lg font-bold tracking-[0.01em] ${className}`.trim()}
    >
      imarah<span className="font-normal opacity-65">.tech</span>
    </span>
  );
}
