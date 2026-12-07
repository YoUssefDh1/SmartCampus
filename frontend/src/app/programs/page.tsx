"use client";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import ErrorBanner from "@/components/ErrorBanner";
import SchoolFilter from "@/components/SchoolFilter";
import SchoolMark from "@/components/SchoolMark";
import Pagination from "@/components/ui/Pagination";
import { programsApi } from "@/lib/api/services";
import { useApi } from "@/lib/api/useApi";
import { CYCLES, LANGUAGES, looksEnglish, money, splitOutcomes } from "@/lib/catalog";

const SIZE = 24;

export default function ProgramsPage() {
  return (
    <Suspense fallback={<ProgramsSkeleton />}>
      <Programs />
    </Suspense>
  );
}

function Programs() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  // Les filtres vivent dans l'adresse : le retour depuis une fiche les conserve et la
  // liste filtrée peut être partagée.
  const q = params.get("q") ?? "";
  const school = params.get("school") ?? "";
  const cycle = params.get("cycle") ?? "";
  const language = params.get("language") ?? "";
  const page = Math.max(1, Number(params.get("page")) || 1);
  const [text, setText] = useState(q);

  function update(changes: Record<string, string>, resetPage = true) {
    const next = new URLSearchParams(params.toString());
    Object.entries(changes).forEach(([key, value]) => (value ? next.set(key, value) : next.delete(key)));
    if (resetPage) next.delete("page");
    const query = next.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  }

  // Recherche déclenchée 300 ms après la dernière frappe.
  useEffect(() => {
    if (text === q) return;
    const timer = setTimeout(() => update({ q: text }), 300);
    return () => clearTimeout(timer);
  }, [text]);

  const schools = useApi(() => programsApi.institutions(), []);
  const { data, error, loading, reload } = useApi(
    () => programsApi.list({ q, school, cycle, language, page, size: SIZE }), [q, school, cycle, language, page]);

  return (
    <>
      <div className="page-intro">
        <h1>Formations</h1>
        <p>
          Formations des établissements, avec les conditions d&apos;admission, les frais et les modalités de
          paiement qu&apos;ils publient.
        </p>
      </div>

      <div className="filters">
        <input className="search" type="search" placeholder="Formation, métier, diplôme…"
               value={text} onChange={(e) => setText(e.target.value)} aria-label="Rechercher une formation" />
        <SchoolFilter value={school} onChange={(value) => update({ school: value })} schools={schools.data ?? []} />
        <select value={cycle} onChange={(e) => update({ cycle: e.target.value })} aria-label="Niveau">
          <option value="">Tous les niveaux</option>
          {Object.entries(CYCLES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select value={language} onChange={(e) => update({ language: e.target.value })} aria-label="Langue d'enseignement">
          <option value="">Toutes les langues</option>
          {Object.entries(LANGUAGES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>

      {error && <ErrorBanner error={error} onRetry={reload} />}
      {loading && !data && <ProgramsSkeleton />}
      {data && data.items.length === 0 && (
        <div className="card empty">
          <p>Aucune formation ne correspond à ces critères.</p>
          {(q || school || cycle || language) && (
            <button className="btn btn-light btn-sm" type="button" onClick={() => { setText(""); update({ q: "", school: "", cycle: "", language: "" }); }}>
              Effacer les filtres
            </button>
          )}
        </div>
      )}

      {data && data.total > 0 && (
        <p className="results-count" role="status">
          {data.total} formation{data.total > 1 ? "s" : ""}{q || school || cycle || language ? " correspondent à vos critères" : ""}
        </p>
      )}

      <div className="grid" aria-busy={loading}>
        {data?.items.map((p) => (
          <Link href={`/programs/${p.id}`} className="card link-card stack program-card" key={p.id}>
            <div className="card-head"><h2 className="card-title">{p.name}</h2><SchoolMark code={p.school} /></div>
            <p className="muted small" style={{ margin: 0 }}>
              {p.level}{p.duration_years ? ` · ${p.duration_years} an${p.duration_years > 1 ? "s" : ""}` : ""}
              {p.teaching_languages.length ? ` · ${p.teaching_languages.map((l) => LANGUAGES[l] ?? l).join(", ")}` : ""}
              {p.specialties_count > 0 ? ` · ${p.specialties_count} spécialité${p.specialties_count > 1 ? "s" : ""}` : ""}
              {isEnglishSheet(p.description, p.career_outcomes) && <> · <span className="program-card-lang">description en anglais</span></>}
            </p>
            <CardSummary description={p.description} outcomes={p.career_outcomes} />
            <div className="spread program-card-foot">
              <span className="small">
                {p.tuition_from != null
                  ? <>À partir de <span className="price">{money(p.tuition_from, p.tuition_currency ?? "TND")}</span></>
                  : <span className="muted">Tarifs sur demande</span>}
              </span>
              <span className="back">Voir la fiche <span aria-hidden="true">→</span></span>
            </div>
          </Link>
        ))}
      </div>
      {data && <Pagination page={page} size={SIZE} total={data.total} showCount={false} onChange={(next) => update({ page: next > 1 ? String(next) : "" }, false)} />}
    </>
  );
}

function isEnglishSheet(description: string | null, outcomes: string | null): boolean {
  return [description, outcomes].some((text) => !!text && looksEnglish(text));
}

/**
 * Une seule règle pour toutes les cartes : les débouchés en français s'il y en a au moins deux,
 * sinon la présentation. Un texte anglais garde sa langue (attribut lang) et la ligne d'informations
 * le signale (« description en anglais »), sans libellé inséré dans la phrase.
 */
function CardSummary({ description, outcomes }: { description: string | null; outcomes: string | null }) {
  const jobs = outcomes ? splitOutcomes(outcomes).filter((job) => !looksEnglish(job)) : [];
  if (jobs.length >= 2 && !looksEnglish(outcomes ?? "")) {
    return (
      <p className="program-card-desc" style={{ margin: 0 }}>
        Débouchés : {jobs.slice(0, 3).map((job) => job.replace(/^Parcours\s+/, "")).join(" · ")}
      </p>
    );
  }
  if (!description) return null;
  return <p className="program-card-desc" style={{ margin: 0 }} lang={looksEnglish(description) ? "en" : undefined}>{description}</p>;
}

function ProgramsSkeleton() {
  return (
    <div className="grid" aria-hidden="true">
      {[0, 1, 2, 3].map((i) => (
        <div className="card skeleton-card" key={i}>
          <span className="skeleton skeleton-title" />
          <span className="skeleton skeleton-line" />
          <span className="skeleton skeleton-line skeleton-short" />
        </div>
      ))}
    </div>
  );
}
