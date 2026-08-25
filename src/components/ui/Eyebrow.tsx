export function Eyebrow({
  children,
  tone = "light",
}: {
  children: React.ReactNode;
  tone?: "light" | "dark";
}) {
  const text = tone === "dark" ? "text-ice" : "text-bronze-text";
  const mark = tone === "dark" ? "bg-ice" : "bg-bronze";

  return (
    <p
      className={`mb-3.5 flex items-center gap-2.5 text-eyebrow font-medium uppercase tracking-[0.15em] ${text}`}
    >
      <span aria-hidden="true" className={`size-[7px] flex-none ${mark}`} />
      {children}
    </p>
  );
}
