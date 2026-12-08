import type { Metadata } from "next";
import { Inter, IBM_Plex_Sans_Arabic, Playfair_Display } from "next/font/google";
import Navbar from "@/components/Navbar";
import FloatingChatWidget from "@/components/FloatingChatWidget";
import SiteFooter from "@/components/SiteFooter";
import PageMotion from "@/components/ui/PageMotion";
import SnackbarHost from "@/components/ui/Snackbar";
import { themeBootstrap } from "@/components/ui/theme";
import { homeIntroBootstrap } from "@/components/ui/homeIntro";
import "./tokens.css";
import "./globals.css";
import "./academic.css";
import "./motion.css";
import "./interface.css";
import "./select.css";
import "./auth-access.css";
import "./snackbar.css";
import "./campus-polish.css";

// Police sobre et lisible, avec sa déclinaison arabe pour les messages écrits en tunisien.
const inter = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});
const playfair = Playfair_Display({
  subsets: ["latin"],
  variable: "--font-serif",
  display: "swap",
});
const plexArabic = IBM_Plex_Sans_Arabic({
  subsets: ["arabic"],
  weight: ["400", "600"],
  variable: "--font-arabic",
  display: "swap",
});

export const metadata: Metadata = {
  // Chaque page complète le titre (« Formations · SmartCampus ») : onglets et historique se distinguent.
  title: { default: "SmartCampus", template: "%s · SmartCampus" },
  description: "Orientation universitaire : formations, admission, frais et assistant d'orientation.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" className={`${inter.variable} ${playfair.variable} ${plexArabic.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeBootstrap + homeIntroBootstrap }} />
      </head>
      <body>
        <a className="skip-link" href="#contenu">Aller au contenu</a>
        <Navbar />
        <main className="container" id="contenu" tabIndex={-1}>{children}</main>
        <PageMotion />
        <SiteFooter />
        <FloatingChatWidget />
        <SnackbarHost />
      </body>
    </html>
  );
}
