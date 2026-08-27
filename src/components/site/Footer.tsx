import Link from "next/link";

import { Container } from "@/components/ui/Container";
import { Wordmark } from "@/components/site/Wordmark";
import { PROJECT, SUPERVISOR } from "@/data/home";

const PROJECT_LINKS = [
  { href: "#problem", label: "Why" },
  { href: "#system", label: "How it works" },
  { href: "#sensors", label: "Sensors" },
  { href: "#ar", label: "AR view" },
  { href: "#model", label: "Crack model" },
  { href: "#dashboard", label: "Dashboard" },
  { href: "#app", label: "The app" },
  { href: "#roadmap", label: "Roadmap" },
  { href: "#team", label: "Team" },
  { href: "#references", label: "References" },
];

export function Footer() {
  return (
    <footer className="bg-slate pt-11 pb-9 text-secondary text-[#C6D4DC]">
      <Container className="flex flex-wrap justify-between gap-6">
        <div>
          <Wordmark className="mb-2 text-[22px] text-bone" />
          <p className="max-w-[38ch]">{PROJECT.tagline}.</p>
          <p className="mt-1.5 max-w-[38ch]">
            Final year project · Department of Computer Science ·{" "}
            {PROJECT.institution}
          </p>
        </div>

        <div className="flex flex-wrap gap-12">
          <div>
            <h4 className="mb-2.5 text-caption font-medium uppercase tracking-[0.09em] text-bone">
              Project
            </h4>
            <ul className="grid grid-cols-2 gap-x-8 gap-y-1.5">
              {PROJECT_LINKS.map(({ href, label }) => (
                <li key={href}>
                  <Link href={href} className="text-ice">
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h4 className="mb-2.5 text-caption font-medium uppercase tracking-[0.09em] text-bone">
              Contact
            </h4>
            <ul className="space-y-1.5">
              <li>{SUPERVISOR.role}: {SUPERVISOR.name}</li>
              <li>
                <a href={PROJECT.site} className="text-ice">
                  imarah.tech
                </a>
              </li>
            </ul>
          </div>
        </div>
      </Container>
    </footer>
  );
}
