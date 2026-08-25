import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { HardwareTable } from "@/components/home/HardwareTable";
import { SENSOR_TYPES } from "@/data/home";

/** Phase 1 is what we are building now, so it gets the action colour. */
const PHASE_CHIP: Record<string, string> = {
  "Phase 1": "bg-[#E3EFF5] text-[#17495E]",
  "Phase 2": "bg-bronze-wash text-bronze-text",
  Optional: "border border-line text-muted",
};

export function SensorTypes() {
  return (
    <section id="sensors" className="border-b border-line py-[clamp(52px,7vw,86px)]">
      <Container>
        <SectionHeading
          eyebrow="What it senses"
          title="Eight measurements, one picture of the building."
        >
          Each sensor answers a different question, and none of them mean much
          on their own. Read together and over months, they show whether a
          building is settling into a new normal or drifting away from one. The
          camera and the laser sensor come first, because everything else is
          easier to place once the building has been seen properly.
        </SectionHeading>

        <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          {SENSOR_TYPES.map(({ name, hardware, description, phase }) => (
            <article
              key={name}
              className="flex flex-col rounded-[10px] border border-line bg-paper p-5"
            >
              <span
                aria-hidden="true"
                className="mb-3.5 flex size-6.5 items-center justify-center rounded-full bg-ice"
              >
                <span className="block size-[9px] rounded-full bg-blue" />
              </span>
              <h3 className="text-card">{name}</h3>
              <p className="mb-1.5 text-caption text-muted">{hardware}</p>
              <p className="flex-1 text-secondary-sm text-muted">{description}</p>
              <span
                className={`mt-3 inline-block self-start rounded-[10px] px-2.5 py-[3px] text-eyebrow tracking-[0.06em] ${PHASE_CHIP[phase]}`}
              >
                {phase}
              </span>
            </article>
          ))}
        </div>

        <HardwareTable />
      </Container>
    </section>
  );
}
