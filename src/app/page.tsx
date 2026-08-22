import { Nav } from "@/components/site/Nav";
import { Footer } from "@/components/site/Footer";
import { Hero } from "@/components/home/Hero";
import { Pipeline } from "@/components/home/Pipeline";
import { SensorTypes } from "@/components/home/SensorTypes";
import { AugmentedReality } from "@/components/home/AugmentedReality";
import { DashboardPreview } from "@/components/home/DashboardPreview";
import { Roles } from "@/components/home/Roles";
import { Vision } from "@/components/home/Vision";
import { Roadmap } from "@/components/home/Roadmap";

export default function Home() {
  return (
    <>
      <Nav />
      <main className="flex-1">
        <Hero />
        <Pipeline />
        <SensorTypes />
        <AugmentedReality />
        <DashboardPreview />
        <Roles />
        <Vision />
        <Roadmap />
      </main>
      <Footer />
    </>
  );
}
