import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { PROJECT, SUPERVISOR, TEAM } from "@/data/home";

export function Team() {
  return (
    <section id="team" className="border-b border-line py-[clamp(52px,7vw,86px)]">
      <Container>
        <SectionHeading eyebrow="Team" title="Who is building it.">
          Final year project at {PROJECT.institution}, supervised by{" "}
          {SUPERVISOR.name}.
        </SectionHeading>

        <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          {TEAM.map(({ name, roll }) => (
            <article
              key={roll}
              className="rounded-[10px] border border-line bg-paper p-5"
            >
              <span
                aria-hidden="true"
                className="mb-3.5 flex size-9 items-center justify-center rounded-full bg-ice font-display text-card font-bold text-slate"
              >
                {name.charAt(0)}
              </span>
              <h3 className="text-card">{name}</h3>
              <p className="sensor-id text-secondary-sm text-muted">{roll}</p>
            </article>
          ))}

          <article className="rounded-[10px] border border-bronze border-dashed bg-[#FBF9F4] p-5">
            <span
              aria-hidden="true"
              className="mb-3.5 flex size-9 items-center justify-center rounded-full bg-bronze-wash font-display text-card font-bold text-bronze-text"
            >
              {SUPERVISOR.name.charAt(0)}
            </span>
            <h3 className="text-card">{SUPERVISOR.name}</h3>
            <p className="text-secondary-sm text-bronze-text">
              {SUPERVISOR.role}
            </p>
          </article>
        </div>

        <div className="mt-6 rounded-[10px] border border-line bg-paper p-5">
          <p className="text-eyebrow font-medium uppercase tracking-[0.15em] text-muted">
            Project title
          </p>
          <p className="mt-2 max-w-[80ch] text-secondary text-ink">
            {PROJECT.title}
          </p>
        </div>
      </Container>
    </section>
  );
}
