"use client";
// Établissements présents dans le catalogue, lus dans la base : aucun nom n'est écrit ici.
import Link from "next/link";
import { SchoolLogo } from "@/components/SchoolMark";
import { programsApi } from "@/lib/api/services";
import { useApi } from "@/lib/api/useApi";

function ArrowIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
      <path d="M4.25 10h11.5m-4.5-4.5 4.5 4.5-4.5 4.5" />
    </svg>
  );
}

export default function SchoolDirectory() {
  const { data, error } = useApi(() => programsApi.institutions(), []);

  if (error) return null;
  if (!data) {
    return (
      <div className="home-schools" aria-hidden="true">
        {[0, 1].map((i) => (
          <div className="home-school" key={i}>
            <span className="skeleton skeleton-title" />
            <span className="skeleton skeleton-line skeleton-short" />
          </div>
        ))}
      </div>
    );
  }
  if (data.length === 0) return null;

  return (
    <section className="home-section" aria-labelledby="home-schools-title">
      <h2 id="home-schools-title">Établissements</h2>
      <div className="home-schools">
        {data.map((school) => (
          <Link key={school.id} href={`/programs?school=${encodeURIComponent(school.code)}`} className="home-school">
            <SchoolLogo code={school.code} height={72} loading="lazy" />
            <span className="home-school-name">{school.name !== school.code ? school.name : school.code}</span>
            <span className="home-school-offer">
              {school.programs_count} formation{school.programs_count > 1 ? "s" : ""} au catalogue
            </span>
            <span className="home-school-link">Voir les formations <ArrowIcon /></span>
          </Link>
        ))}
      </div>
    </section>
  );
}
