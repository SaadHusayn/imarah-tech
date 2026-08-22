import Link from "next/link";

import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { ElevationFigure } from "@/components/home/ElevationFigure";

export function Hero() {
  return (
    <section className="hero-grid relative overflow-hidden border-b border-line">
      <Container className="relative grid items-center gap-6 pt-12 pb-9 md:grid-cols-[1.15fr_0.85fr] md:gap-[clamp(24px,5vw,56px)] md:pt-[clamp(48px,8vw,88px)] md:pb-[clamp(44px,7vw,76px)]">
        <div>
          <Eyebrow>Final year project · 2026 to 27</Eyebrow>
          <h1 className="max-w-[13ch] text-hero">
            One place to run the whole building.
          </h1>
          <p className="mt-5 max-w-[46ch] text-lede text-muted">
            Sensors and cameras watch the structure, the drainage and the power.
            Structura turns what they read into a health index, an early
            warning, and a job for someone to do. Management, site staff and
            residents all work from the same app.
          </p>

          <div className="mt-6.5 flex flex-wrap gap-2.5">
            <Link
              href="#system"
              className="rounded-[7px] border border-transparent bg-blue px-5 py-2.5 text-body text-white no-underline hover:bg-[#276A88] hover:no-underline"
            >
              See how it works
            </Link>
            <Link
              href="#roadmap"
              className="rounded-[7px] border border-[#B4C0C6] px-5 py-2.5 text-body text-slate no-underline hover:border-slate hover:no-underline"
            >
              See the roadmap
            </Link>
          </div>

          <p className="reading mt-5.5 text-caption text-muted">
            8 measurements · 1 gateway per building · 1 app for everyone
          </p>
        </div>

        <ElevationFigure />
      </Container>
    </section>
  );
}
