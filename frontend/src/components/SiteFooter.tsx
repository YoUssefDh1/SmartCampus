import Link from "next/link";

// Coordonnées publiées par les établissements (base de connaissances). Pas de logo : SmartCampus
// reste une plateforme neutre au service des deux écoles.
const SCHOOLS = [
  { code: "IIT", name: "Institut International de Technologie", email: "info@iit.tn", phone: "74 465 020",
    tel: "+21674465020", address: null },
  { code: "ISB", name: "International School of Business", email: "info@isb.ens.tn", phone: "+216 74 248 222",
    tel: "+21674248222", address: "Route de Tunis Km 10, Sfax" },
];

export default function SiteFooter() {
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
            <p className="site-footer-title">{school.code}<span>{school.name}</span></p>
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
