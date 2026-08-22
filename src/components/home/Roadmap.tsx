import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { PHASES, ROADMAP_UPDATED, type Tier } from "@/data/home";

const TIER_CHIP: Record<Tier, string> = {
  committed: "bg-slate text-bone",
  planned: "bg-ice text-[#123A4D]",
  optional: "border border-line text-muted",
};

/** The pip on the rail says how firm the phase is, alongside its tier chip. */
const TIER_PIP: Record<Tier, string> = {
  committed: "bg-slate",
  planned: "border-2 border-blue bg-paper",
  optional: "border-2 border-dashed border-bronze bg-paper",
};

const TIERS: Tier[] = ["committed", "planned", "optional"];

const TIER_LABEL: Record<Tier, string> = {
  committed: "Committed",
  planned: "Planned",
  optional: "Optional",
};

export function Roadmap() {
  return (
    <section id="roadmap" className="border-b border-line py-[clamp(52px,7vw,86px)]">
      <Container>
        <SectionHeading
          eyebrow="Roadmap"
          title="Grouped by confidence, not just by date."
        >
          A single year is not long enough to build all of this well. Rather
          than promise the whole vision by June, the scope is split into what we
          have committed to, what we plan to reach, and what we will attempt if
          the first three phases land on time.
        </SectionHeading>

        <ul className="mb-6.5 flex flex-wrap gap-2">
          {TIERS.map((tier) => (
            <li
              key={tier}
              className={`rounded-xl px-3 py-1.5 text-caption ${TIER_CHIP[tier]}`}
            >
              {TIER_LABEL[tier]}
            </li>
          ))}
        </ul>

        <ol>
          {PHASES.map(({ name, when, description, deliverable, tier }, i) => (
            <li key={name} className="grid grid-cols-[22px_1fr] gap-4">
              <div aria-hidden="true" className="flex flex-col items-center pt-1.5">
                <span
                  className={`size-[11px] flex-none rounded-full ${TIER_PIP[tier]}`}
                />
                {i < PHASES.length - 1 ? (
                  <span className="min-h-6 w-px flex-1 bg-line" />
                ) : null}
              </div>

              <article
                className={`mb-3.5 rounded-[10px] border p-5 ${
                  tier === "optional"
                    ? "border-dashed border-bronze bg-[#FBF9F4]"
                    : "border-line bg-paper"
                }`}
              >
                <div className="flex flex-wrap items-baseline justify-between gap-3.5">
                  <h3 className="text-card-lg">{name}</h3>
                  <span className="reading whitespace-nowrap text-secondary-sm text-muted">
                    {when}
                  </span>
                </div>
                <p className="mt-1.5 text-secondary text-muted">{description}</p>
                <span
                  className={`mt-3 inline-block rounded-xl px-3 py-1 text-caption ${
                    tier === "optional"
                      ? "bg-bronze-wash text-bronze-text"
                      : "bg-[#E3EFF5] text-[#17495E]"
                  }`}
                >
                  {deliverable}
                </span>
              </article>
            </li>
          ))}
        </ol>

        <p className="reading mt-5 text-secondary-sm text-muted">
          {ROADMAP_UPDATED}
        </p>
      </Container>
    </section>
  );
}
