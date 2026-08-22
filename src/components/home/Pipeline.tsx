import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { SignalChain } from "@/components/home/SignalChain";
import { PIPELINE_STEPS } from "@/data/home";

export function Pipeline() {
  return (
    <section id="system" className="border-b border-line py-[clamp(52px,7vw,86px)]">
      <Container>
        <SectionHeading
          eyebrow="How it works"
          title="From a sensor on a wall to a job on someone's phone."
        >
          Nothing in the chain is exotic. Cheap boards take the readings, one
          small computer in the building collects them, and the work of turning
          numbers into advice happens in the cloud where the history lives.
        </SectionHeading>

        <SignalChain />

        <ol className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          {PIPELINE_STEPS.map(({ step, title, hardware, description }) => (
            <li
              key={step}
              className="rounded-[10px] border border-line bg-paper p-5"
            >
              <p className="reading mb-2.5 text-eyebrow font-medium tracking-[0.15em] text-bronze-text">
                {step}
              </p>
              <h3 className="mb-1.5 text-card">{title}</h3>
              <p className="mb-3 text-secondary-sm text-muted">{description}</p>
              <span className="inline-block rounded-[10px] bg-[#E3EFF5] px-2.5 py-[3px] text-eyebrow tracking-[0.06em] text-[#17495E]">
                {hardware}
              </span>
            </li>
          ))}
        </ol>
      </Container>
    </section>
  );
}
