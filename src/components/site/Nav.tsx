import Link from "next/link";

import { Container } from "@/components/ui/Container";
import { Wordmark } from "@/components/site/Wordmark";
import { NAV_LINKS } from "@/data/home";

export function Nav() {
  return (
    <header className="sticky top-0 z-20 bg-slate">
      <Container className="flex h-15 items-center justify-between gap-4">
        <Wordmark className="text-bone" />

        <nav aria-label="Main" className="hidden gap-6.5 md:flex">
          {NAV_LINKS.map(({ href, label }) => (
            <Link
              key={href}
              href={href}
              className="text-secondary text-[#C6D4DC] no-underline hover:text-bone hover:no-underline"
            >
              {label}
            </Link>
          ))}
        </nav>

        <Link
          href="#roadmap"
          className="rounded-md bg-blue px-4 py-2 text-secondary text-white no-underline hover:bg-[#276A88] hover:no-underline"
        >
          See the roadmap
        </Link>
      </Container>
    </header>
  );
}
