import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { VISION } from "@/data/home";

export function Vision() {
  return (
    <section id="vision" className="border-b border-line py-[clamp(52px,7vw,86px)]">
      <Container>
        <SectionHeading
          eyebrow="The long view"
          title="Where we want this to end up."
        >
          The final year project is the first slice of something larger. These
          are the things we are building towards, so that the decisions we make
          this year still hold up later.
        </SectionHeading>

        <div className="grid gap-3.5 sm:grid-cols-2">
          {VISION.map(({ title, description }, i) => (
            <article
              key={title}
              className="rounded-[10px] border border-line bg-paper p-5"
            >
              <span
                aria-hidden="true"
                className="mb-3.5 block h-[3px] w-8 bg-bronze"
              />
              <h3 className="mb-1.5 text-card">
                <span className="reading mr-2 font-ui text-secondary-sm font-normal text-muted">
                  {String(i + 1).padStart(2, "0")}
                </span>
                {title}
              </h3>
              <p className="text-secondary text-muted">{description}</p>
            </article>
          ))}
        </div>
      </Container>
    </section>
  );
}
