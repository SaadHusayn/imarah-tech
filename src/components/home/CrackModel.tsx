import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { CrackModelFigure } from "@/components/home/CrackModelFigure";
import { CRACK_MODEL } from "@/data/home";

export function CrackModel() {
  return (
    <section id="model" className="border-b border-line py-[clamp(52px,7vw,86px)]">
      <Container>
        <SectionHeading eyebrow="Crack detection model" title={CRACK_MODEL.title}>
          {CRACK_MODEL.body[0]}
        </SectionHeading>

        <div className="rounded-xl border border-line bg-paper p-6 md:p-9">
          <CrackModelFigure />

          <ol className="mt-8 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            {CRACK_MODEL.steps.map(({ title, description }, i) => (
              <li key={title} className="border-t border-line-soft pt-3.5">
                <p className="reading mb-1 text-eyebrow font-medium tracking-[0.15em] text-bronze-text">
                  {String(i + 1).padStart(2, "0")}
                </p>
                <h3 className="mb-1 text-card">{title}</h3>
                <p className="text-secondary-sm text-muted">{description}</p>
              </li>
            ))}
          </ol>
        </div>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <p className="max-w-[68ch] text-secondary text-muted">
            {CRACK_MODEL.body[1]}
          </p>
          <p className="max-w-[68ch] text-secondary text-muted">
            {CRACK_MODEL.training}
          </p>
        </div>
      </Container>
    </section>
  );
}
