import { Eyebrow } from "@/components/ui/Eyebrow";

export function SectionHeading({
  eyebrow,
  title,
  children,
}: {
  eyebrow: string;
  title: string;
  children?: React.ReactNode;
}) {
  return (
    <header className="mb-9 max-w-[52ch]">
      <Eyebrow>{eyebrow}</Eyebrow>
      <h2 className="text-section">{title}</h2>
      {children ? (
        <p className="mt-3 text-body text-muted">{children}</p>
      ) : null}
    </header>
  );
}
