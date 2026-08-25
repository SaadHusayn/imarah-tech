import { Container } from "@/components/ui/Container";
import { REFERENCES } from "@/data/home";

export function References() {
  return (
    <section id="references" className="border-b border-line py-[clamp(40px,5vw,64px)]">
      <Container>
        <h2 className="mb-5 text-card-lg">References</h2>
        <ol className="grid gap-2.5 md:grid-cols-2">
          {REFERENCES.map(({ n, text, href }) => (
            <li key={n} className="flex gap-2.5 text-caption text-muted">
              <span className="reading flex-none text-bronze-text">[{n}]</span>
              <span>
                {text}{" "}
                <a
                  href={href}
                  target="_blank"
                  rel="noreferrer"
                  className="break-all"
                >
                  {href.replace("https://", "")}
                </a>
              </span>
            </li>
          ))}
        </ol>
      </Container>
    </section>
  );
}
