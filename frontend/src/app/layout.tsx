import type { Metadata } from "next";
import { IBM_Plex_Sans, IBM_Plex_Sans_Arabic } from "next/font/google";
import Navbar from "@/components/Navbar";
import FloatingChatWidget from "@/components/FloatingChatWidget";
import SiteFooter from "@/components/SiteFooter";
import "./globals.css";

// Police sobre et lisible, avec sa déclinaison arabe pour les messages écrits en tunisien.
const plexSans = IBM_Plex_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-sans",
  display: "swap",
});
const plexArabic = IBM_Plex_Sans_Arabic({
  subsets: ["arabic"],
  weight: ["400", "600"],
  variable: "--font-arabic",
  display: "swap",
});

export const metadata: Metadata = {
  title: "SmartCampus AI",
  description: "Orientation universitaire : formations, admission, frais et assistant d'orientation.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" className={`${plexSans.variable} ${plexArabic.variable}`}>
      <body>
        <Navbar />
        <main className="container">{children}</main>
        <SiteFooter />
        <FloatingChatWidget />
      </body>
    </html>
  );
}
