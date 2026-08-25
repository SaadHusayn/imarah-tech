import Link from "next/link";

import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { ElevationFigure } from "@/components/home/ElevationFigure";
import { PROJECT } from "@/data/home";

export function Hero() {
  return (
    <section className="hero-grid relative overflow-hidden border-b border-line">
      <Container className="relative grid items-center gap-6 pt-12 pb-9 md:grid-cols-[1.15fr_0.85fr] md:gap-[clamp(24px,5vw,56px)] md:pt-[clamp(48px,8vw,88px)] md:pb-[clamp(44px,7vw,76px)]">
        <div>
          <Eyebrow>Final year project · {PROJECT.institution}</Eyebrow>
          <h1 className="max-w-[16ch] text-hero">{PROJECT.tagline}.</h1>
          <p className="mt-5 max-w-[48ch] text-lede text-muted">
            Low-cost sensor nodes read a building continuously. A cloud risk
            engine turns what they read into one health index and five plainly
            worded states, each with an action and a timeframe. An augmented
            reality view puts every reading back on the wall it came from.
          </p>

          <div className="mt-6.5 flex flex-wrap gap-2.5">
            <Link
              href="#system"
              className="rounded-[7px] border border-transparent bg-blue px-5 py-2.5 text-body text-white no-underline hover:bg-[#276A88] hover:no-underline"
            >
              See how it works
            </Link>
            <Link
              href="#problem"
              className="rounded-[7px] border border-[#B4C0C6] px-5 py-2.5 text-body text-slate no-underline hover:border-slate hover:no-underline"
            >
              Why it matters
            </Link>
          </div>

          <p className="reading mt-5.5 text-caption text-muted">
            8 measurements · 6 modules · 3 roles in one app
          </p>
        </div>

        <ElevationFigure />
      </Container>
    </section>
  );
}
