import type { Metadata } from "next";
import { Inter, News_Cycle } from "next/font/google";
import "./globals.css";

const newsCycle = News_Cycle({
  variable: "--font-news-cycle",
  subsets: ["latin"],
  weight: ["400", "700"],
  display: "swap",
});

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL("https://imarah.tech"),
  title: "imarah.tech · AIoT structural health monitoring",
  description:
    "A final year project at FAST NUCES Karachi. Low-cost ESP32, camera and LiDAR nodes read a building continuously, a cloud risk engine turns the readings into one health index and five plain states, and an augmented reality view pins every reading to the spot it came from.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${newsCycle.variable} ${inter.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
