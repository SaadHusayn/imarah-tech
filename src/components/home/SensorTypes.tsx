import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { SENSOR_TYPES } from "@/data/home";

export function SensorTypes() {
  return (
    <section id="system" className="border-b border-line py-[clamp(52px,7vw,86px)]">
      <Container>
        <SectionHeading
          eyebrow="What it senses"
          title="Four measurements, one picture of the structure."
        >
          Each sensor type answers a different question. Read together and over
          time, they show whether a building is settling into a new normal or
          drifting away from one.
        </SectionHeading>

        <div className="grid gap-3.5 [grid-template-columns:repeat(auto-fit,minmax(210px,1fr))]">
          {SENSOR_TYPES.map(({ name, description, phase }) => (
            <article
              key={name}
              className="rounded-[10px] border border-line bg-paper p-5"
            >
              <span
                aria-hidden="true"
                className="mb-3.5 flex size-6.5 items-center justify-center rounded-full bg-ice"
              >
                <span className="block size-[9px] rounded-full bg-blue" />
              </span>
              <h3 className="mb-1.5 text-card">{name}</h3>
              <p className="text-secondary-sm text-muted">{description}</p>
              <span className="mt-3 inline-block rounded-[10px] bg-bronze-wash px-2.5 py-[3px] text-eyebrow tracking-[0.06em] text-bronze-text">
                {phase}
              </span>
            </article>
          ))}
        </div>
      </Container>
    </section>
  );
}
