import Link from "next/link";

import { Container } from "@/components/ui/Container";

const PROJECT_LINKS = [
  { href: "#system", label: "How it works" },
  { href: "#sensors", label: "Sensors" },
  { href: "#ar", label: "AR view" },
  { href: "#dashboard", label: "Dashboard" },
  { href: "#app", label: "The app" },
  { href: "#vision", label: "The long view" },
  { href: "#roadmap", label: "Roadmap" },
];

export function Footer() {
  return (
    <footer id="team" className="bg-slate pt-11 pb-9 text-secondary text-[#C6D4DC]">
      <Container className="flex flex-wrap justify-between gap-6">
        <div>
          <h3 className="mb-2 text-[22px] leading-tight text-bone">Structura</h3>
          <p className="max-w-[34ch]">
            Structural health monitoring and building management, from the
            sensor on the wall to the app in your hand.
          </p>
          <p className="mt-1.5">
            Final year project · FAST NUCES
          </p>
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
              <li>Supervisor: Dr Farrukh Shahid</li>
              <li>
                <a href="mailto:team@structura.example" className="text-ice">
                  23K-0927
                  23K-0705
                  23I-0124
                </a>
              </li>
            </ul>
          </div>
        </div>
      </Container>
    </footer>
  );
}
