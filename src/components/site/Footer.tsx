import Link from "next/link";

import { Container } from "@/components/ui/Container";

const PROJECT_LINKS = [
  { href: "#system", label: "System" },
  { href: "#dashboard", label: "Dashboard" },
  { href: "#roadmap", label: "Roadmap" },
];

export function Footer() {
  return (
    <footer id="team" className="bg-slate pt-11 pb-9 text-secondary text-[#C6D4DC]">
      <Container className="flex flex-wrap justify-between gap-6">
        <div>
          <h3 className="mb-2 text-[22px] leading-tight text-bone">Structura</h3>
          <p>Final year project · Department of Computer Science</p>
        </div>

        <div className="flex flex-wrap gap-12">
          <div>
            <h4 className="mb-2.5 text-caption font-medium uppercase tracking-[0.09em] text-bone">
              Project
            </h4>
            <ul className="space-y-1.5">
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
              <li>Supervisor: TBC</li>
              <li>
                <a href="mailto:team@structura.example" className="text-ice">
                  team@structura.example
                </a>
              </li>
            </ul>
          </div>
        </div>
      </Container>
    </footer>
  );
}
