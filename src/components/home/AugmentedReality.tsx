import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { ARFigure } from "@/components/home/ARFigure";
import { AR } from "@/data/home";

export function AugmentedReality() {
  return (
    <section
      id="ar"
      className="border-b border-line py-[clamp(52px,7vw,86px)]"
    >
      <Container>
        <div className="grid items-center gap-8 rounded-xl border border-line bg-paper p-6 md:grid-cols-[1.1fr_0.9fr] md:p-9">
          <div>
            <Eyebrow>Augmented reality · {AR.eyebrow}</Eyebrow>
            <h2 className="max-w-[20ch] text-section">{AR.title}</h2>
            {AR.body.map((paragraph) => (
              <p key={paragraph} className="mt-3 max-w-[58ch] text-body text-muted">
                {paragraph}
              </p>
            ))}

            <ul className="mt-6 grid gap-2.5 sm:grid-cols-2">
              {AR.points.map((point) => (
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
          </div>

          <div className="flex justify-center">
            <ARFigure />
          </div>
        </div>
      </Container>
    </section>
  );
}
