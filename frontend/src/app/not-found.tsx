import Link from "next/link";
import { SchoolLogo } from "@/components/SchoolMark";
import { SCHOOLS, schoolsSentence } from "@/lib/schools";

export default function NotFound() {
  return (
    <section className="not-found" aria-labelledby="not-found-title">
      <div className="not-found-copy">
        <ul className="not-found-schools" aria-label="Établissements SmartCampus">
          {SCHOOLS.map((school) => (
            <li key={school.code}><SchoolLogo code={school.code} height={48} /></li>
          ))}
        </ul>
        <div>
          <h1 id="not-found-title"><span className="sr-only">Erreur 404. </span>Page introuvable</h1>
          <p>Le lien a peut-être changé. Retrouvez votre chemin depuis l’accueil ou consultez les formations {schoolsSentence("of")}.</p>
        </div>
        <div className="not-found-actions">
          <Link href="/" className="btn btn-gold">Retour à l&apos;accueil</Link>
          <Link href="/programs" className="not-found-catalog">Voir les formations</Link>
        </div>
      </div>
      <div className="not-found-visual" aria-hidden="true">
        <svg className="not-found-perimeter" aria-hidden="true" focusable="false">
          <rect width="100%" height="100%" rx="16" pathLength="100" />
        </svg>
        <div className="not-found-code"><span>4</span><span>0</span><span>4</span></div>
      </div>
    </section>
  );
}
