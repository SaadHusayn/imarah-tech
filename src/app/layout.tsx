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
  title: "Structura · building health monitoring",
  description:
    "Sensors and cameras watch the structure, the drainage and the power of a building, and turn what they read into a health index, an early warning and a job for someone to do.",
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
