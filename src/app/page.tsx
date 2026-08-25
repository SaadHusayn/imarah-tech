import { Nav } from "@/components/site/Nav";
import { Footer } from "@/components/site/Footer";
import { Hero } from "@/components/home/Hero";
import { Problem } from "@/components/home/Problem";
import { Pipeline } from "@/components/home/Pipeline";
import { SensorTypes } from "@/components/home/SensorTypes";
import { AugmentedReality } from "@/components/home/AugmentedReality";
import { CrackModel } from "@/components/home/CrackModel";
import { DashboardPreview } from "@/components/home/DashboardPreview";
import { Roles } from "@/components/home/Roles";
import { Vision } from "@/components/home/Vision";
import { Roadmap } from "@/components/home/Roadmap";
import { Team } from "@/components/home/Team";
import { References } from "@/components/home/References";

export default function Home() {
  return (
    <>
      <Nav />
      <main className="flex-1">
        <Hero />
        <Problem />
        <Pipeline />
        <SensorTypes />
        <AugmentedReality />
        <CrackModel />
        <DashboardPreview />
        <Roles />
        <Vision />
        <Roadmap />
        <Team />
        <References />
      </main>
      <Footer />
    </>
  );
}
