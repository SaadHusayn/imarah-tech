import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { ROLES } from "@/data/home";

export function Roles() {
  return (
    <section id="app" className="border-b border-line py-[clamp(52px,7vw,86px)]">
      <Container>
        <SectionHeading
          eyebrow="The app"
          title="One app, three ways of looking at it."
        >
          The same building looks different depending on who is asking. Everyone
          signs into the same system and sees the part of it that is theirs.
        </SectionHeading>

        <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
          {ROLES.map(({ name, who, points }) => (
            <article
              key={name}
              className="rounded-[10px] border border-line bg-paper p-5"
            >
              <h3 className="text-card">{name}</h3>
              <p className="mb-4 text-caption text-muted">{who}</p>
              <ul className="space-y-2.5">
                {points.map((point) => (
                  <li
                    key={point}
                    className="flex gap-2.5 text-secondary-sm text-muted"
                  >
                    <span
                      aria-hidden="true"
                      className="mt-2 size-[5px] flex-none rounded-full bg-blue"
                    />
                    <span>{point}</span>
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      </Container>
    </section>
  );
}
