import { Nav } from "@/components/site/Nav";
import { Footer } from "@/components/site/Footer";
import { Hero } from "@/components/home/Hero";
import { SensorTypes } from "@/components/home/SensorTypes";
import { DashboardPreview } from "@/components/home/DashboardPreview";
import { Roadmap } from "@/components/home/Roadmap";

export default function Home() {
  return (
    <>
      <Nav />
      <main className="flex-1">
        <Hero />
        <SensorTypes />
        <DashboardPreview />
        <Roadmap />
      </main>
      <Footer />
    </>
  );
}
