"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { SchoolLogo } from "@/components/SchoolMark";
import { SCHOOLS } from "@/lib/schools";

export default function SiteFooter() {
  const pathname = usePathname();
  // Écrans du personnel : un pied de page discret, sans les contacts destinés aux candidats. Le dossier
  // candidat affiche déjà les contacts de son école dans son bloc d'aide : inutile de les répéter.
  if (pathname === "/manager" || pathname.startsWith("/manager/") || pathname === "/candidate") {
    return (
      <footer className="site-footer site-footer-slim">
        <div className="site-footer-inner">
          <p className="site-footer-brand">Smart<span>Campus</span></p>
          <nav className="site-footer-links" aria-label="Informations">
            <Link href="/confidentialite">Données personnelles</Link>
          </nav>
        </div>
      </footer>
    );
  }
  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <div className="site-footer-about">
          <p className="site-footer-brand">Smart<span>Campus</span></p>
          <p>
            Orientation et préinscription pour les formations de l&apos;IIT et de l&apos;ISB. Les réponses de
            l&apos;assistant sont indicatives : seul l&apos;établissement fait foi.
          </p>
        </div>
        {SCHOOLS.map((school) => (
          <address className="site-footer-school" key={school.code}>
            <SchoolLogo code={school.code} height={56} loading="lazy" />
            <a href={`mailto:${school.email}`}>{school.email}</a>
            <a href={`tel:${school.tel}`}>{school.phone}</a>
            {school.address && <span>{school.address}</span>}
          </address>
        ))}
        <nav className="site-footer-links" aria-label="Informations">
          <Link href="/programs">Formations</Link>
          <Link href="/chat">Assistant</Link>
          <Link href="/confidentialite">Données personnelles</Link>
        </nav>
      </div>
    </footer>
  );
}
