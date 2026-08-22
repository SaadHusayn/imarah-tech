export function Container({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`mx-auto w-full max-w-[1120px] px-(--gut) ${className}`.trim()}
    >
      {children}
    </div>
  );
}
