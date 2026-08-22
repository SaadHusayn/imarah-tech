export function Eyebrow({ children }: { children: React.ReactNode }) {
  return (
    <p className="mb-3.5 flex items-center gap-2.5 text-eyebrow font-medium uppercase tracking-[0.15em] text-bronze-text">
      <span aria-hidden="true" className="size-[7px] flex-none bg-bronze" />
      {children}
    </p>
  );
}
