import Link from "next/link";

import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { ElevationFigure } from "@/components/home/ElevationFigure";

export function Hero() {
  return (
    <section className="hero-grid relative overflow-hidden border-b border-line">
      <Container className="relative grid items-center gap-6 pt-12 pb-9 md:grid-cols-[1.15fr_0.85fr] md:gap-[clamp(24px,5vw,56px)] md:pt-[clamp(48px,8vw,88px)] md:pb-[clamp(44px,7vw,76px)]">
        <div>
          <Eyebrow>Final year project · 2026–27</Eyebrow>
          <h1 className="max-w-[11ch] text-hero">
            Know your building before it tells you.
          </h1>
          <p className="mt-5 max-w-[44ch] text-lede text-muted">
            Vibration, tilt and strain sensors on every floor, read continuously
            and turned into plain-language risk reports for the people who
            manage the place.
          </p>

          <div className="mt-6.5 flex flex-wrap gap-2.5">
            <Link
              href="#roadmap"
              className="rounded-[7px] border border-transparent bg-blue px-5 py-2.5 text-body text-white no-underline hover:bg-[#276A88] hover:no-underline"
            >
              See the roadmap
            </Link>
            <Link
              href="#system"
              className="rounded-[7px] border border-[#B4C0C6] px-5 py-2.5 text-body text-slate no-underline hover:border-slate hover:no-underline"
            >
              How it works
            </Link>
          </div>

          <p className="reading mt-5.5 text-caption text-muted">
            20 nodes · 4 sensor types · 1 test structure
          </p>
        </div>

        <ElevationFigure />
      </Container>
    </section>
  );
}
