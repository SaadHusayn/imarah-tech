import Link from "next/link";

import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { GAPS, PROBLEM_STATS } from "@/data/home";

export function Problem() {
  return (
    <>
      <section id="problem" className="bg-slate py-[clamp(52px,7vw,86px)]">
        <Container>
          <Eyebrow tone="dark">Why we are building this</Eyebrow>
          <h2 className="max-w-[22ch] text-section text-bone">
            A building that has been declared dangerous produces no data about
            itself.
          </h2>
          <p className="mt-3 max-w-[68ch] text-body text-[#C6D4DC]">
            The standard for multi-storey buildings in Pakistan is periodic
            manual inspection. An engineer visits, looks at the building, and
            files a report. Between two visits, which can be years apart, nobody
            is watching it at all.
          </p>

          <dl className="mt-9 grid gap-px overflow-hidden rounded-xl bg-[#2B4B5C] sm:grid-cols-2 lg:grid-cols-4">
            {PROBLEM_STATS.map(({ value, label }) => (
              <div key={label} className="bg-slate p-5">
                <dt className="reading text-metric-lg font-medium text-bone">
                  {value}
                </dt>
                <dd className="mt-1 text-secondary-sm text-[#A9BEC8]">
                  {label}
                </dd>
              </div>
            ))}
          </dl>

          <p className="mt-6 max-w-[68ch] text-secondary-sm text-[#A9BEC8]">
            The building in Lyari had been declared dangerous by the Sindh
            Building Control Authority in 2023 and had been served evacuation
            notices, yet people were still living in it on the morning it fell.
            Nobody could tell a building with years of life left from one with
            days, because nothing was measuring either of them.{" "}
            <Link href="#references" className="text-ice">
              Sources
            </Link>
            .
          </p>
        </Container>
      </section>

      <section className="border-b border-line py-[clamp(52px,7vw,86px)]">
        <Container>
          <SectionHeading
            eyebrow="What existing work misses"
            title="The sensing problem is largely solved. The delivery problem is not."
          >
            Low-cost boards have already been validated against commercial
            instruments for vibration, tilt and crack measurement. What does not
            exist is a deployable system that carries those readings all the way
            to the people who are supposed to act on them.
          </SectionHeading>

          <div className="grid gap-3.5 lg:grid-cols-3">
            {GAPS.map(({ title, description }) => (
              <article
                key={title}
                className="rounded-[10px] border border-line bg-paper p-5"
              >
                <span
                  aria-hidden="true"
                  className="mb-3.5 block h-[3px] w-8 bg-bronze"
                />
                <h3 className="mb-1.5 text-card">{title}</h3>
                <p className="text-secondary text-muted">{description}</p>
              </article>
            ))}
          </div>
        </Container>
      </section>
    </>
  );
}
