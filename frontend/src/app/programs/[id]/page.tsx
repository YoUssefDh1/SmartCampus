"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import ErrorBanner from "@/components/ErrorBanner";
import { BackArrow } from "@/components/ui/ActionIcons";
import SchoolMark, { SchoolLogo } from "@/components/SchoolMark";
import { programsApi } from "@/lib/api/services";
import { useApi } from "@/lib/api/useApi";
import {
  FEE_TYPES, LANGUAGES, PAYMENT_METHODS, day, looksEnglish, money, splitOutcomes, validity,
} from "@/lib/catalog";
import type { AdmissionRequirementPublic, Installment, ProgramCurriculum, TuitionFeePublic } from "@/types/api";

function ProgramsBackLink() {
  return <Link href="/programs" className="action-back"><BackArrow /><span>Toutes les formations</span></Link>;
}

/** Frais de scolarité cumulés sur la durée de la formation, si chaque année a un tarif publié. */
function tuitionEstimate(fees: TuitionFeePublic[], years: number | null): { amount: number; currency: string } | null {
  if (!years) return null;
  const tuition = fees.filter((fee) => fee.fee_type === "tuition");
  if (!tuition.length || new Set(tuition.map((fee) => fee.currency)).size > 1) return null;
  let amount = 0;
  for (let year = 1; year <= years; year += 1) {
    const fee = tuition.find((f) => f.study_year === year) ?? tuition.find((f) => f.study_year == null);
    if (!fee) return null;
    amount += fee.amount;
  }
  return { amount, currency: tuition[0].currency };
}

const AUDIENCES: Record<string, string> = { TND: "Étudiants tunisiens", EUR: "Étudiants internationaux", USD: "Étudiants internationaux" };

export default function ProgramDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: p, error, loading, reload } = useApi(() => programsApi.get(id), [id]);
  const curriculum = useApi(() => programsApi.curriculum(id), [id]);

  // Titre d'onglet propre à la fiche : « Cycle Ingénieur en Génie Civil · IIT · SmartCampus ».
  useEffect(() => {
    if (p) document.title = `${p.name} · ${p.school} · SmartCampus`;
  }, [p]);

  if (loading) return <DetailSkeleton />;
  if (error || !p) return (<><ProgramsBackLink />{error && <ErrorBanner error={error} onRetry={reload} />}</>);

  const byCategory = (cat: string) => p.admission_requirements.filter((r) => r.category === cat);
  const showStudyYear = p.tuition_fees.some((f) => f.study_year != null);
  const estimate = tuitionEstimate(p.tuition_fees, p.duration_years);
  const askHref = `/chat?q=${encodeURIComponent(`À propos de la formation « ${p.name} » (${p.school}) : `)}`;
  const applyHref = `/candidate?program=${encodeURIComponent(p.id)}#preinscription`;
  const outcomes = p.career_outcomes ? splitOutcomes(p.career_outcomes) : [];
  const english = !!p.description && looksEnglish(p.description);
  const facts = [
    { label: "Durée", value: p.duration_years ? `${p.duration_years} an${p.duration_years > 1 ? "s" : ""}` : null },
    { label: "Diplôme", value: p.degree },
    { label: "Capacité d'accueil", value: p.capacity != null ? `${p.capacity} places` : null },
    { label: "Langues d'enseignement", value: p.teaching_languages.map((l) => LANGUAGES[l] ?? l).join(", ") || null },
  ].filter((fact): fact is { label: string; value: string } => !!fact.value);

  return (
    <>
      <ProgramsBackLink />
      <div className="hero program-hero">
        <div>
          <div className="row"><SchoolMark code={p.school} /><span className="tag">{p.level}</span></div>
          <h1 style={{ marginTop: 8 }}>{p.name}</h1>
          {p.institution_name && p.institution_name !== p.school && <p className="muted" style={{ margin: 0 }}>{p.institution_name}</p>}
        </div>
        <div className="program-hero-logo"><SchoolLogo code={p.school} height={64} /></div>
      </div>

      <div className="program-layout">
      <aside className="program-aside" aria-label="L'essentiel">
        <div className="program-aside-card">
          {p.tuition_from != null && (
            <div className="program-price">
              <div className="muted small">Frais de scolarité à partir de</div>
              <div className="kpi">{money(p.tuition_from, p.tuition_currency ?? "TND")}</div>
              <div className="muted small">1re année, à titre indicatif</div>
            </div>
          )}
          {facts.length > 0 && (
            <dl className="facts">
              {facts.map((fact) => <Info key={fact.label} label={fact.label} value={fact.value} />)}
            </dl>
          )}
          <div className="program-aside-actions">
            <Link href={applyHref} className="btn">Candidater à cette formation</Link>
            <Link href={askHref} className="btn btn-secondary">Poser une question</Link>
          </div>
        </div>
      </aside>

      <div className="program-main">
      {p.description && (
        <section className="section">
          <h2>Présentation</h2>
          {english && <p className="muted small">Présentation fournie en anglais par l&apos;établissement.</p>}
          <p className="prose" lang={english ? "en" : undefined}>{p.description}</p>
        </section>
      )}
      {p.career_outcomes && (
        <section className="section">
          <h2>Débouchés</h2>
          {outcomes.length > 0
            ? <ul className="prose outcomes">{outcomes.map((item) => <li key={item}>{item}</li>)}</ul>
            : <p className="prose">{p.career_outcomes}</p>}
        </section>
      )}

      {p.specialties.length > 0 && (
        <section className="section">
          <h2>Spécialités</h2>
          <ul className="specialty-list">
            {p.specialties.map((s) => {
              const target = curriculum.data?.curricula.find((c) => c.specialty_name === s.name);
              return (
                <li key={s.id}>
                  <h3>{s.name}</h3>
                  {s.description && <p className="muted small">{s.description}</p>}
                  {target && (
                    <a className="inline-link small" href={`#cursus-${target.id}`} onClick={() => openCurriculum(target.id)}>
                      Voir son programme pédagogique
                    </a>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}

      <section className="section">
        <h2>Conditions d&apos;admission</h2>
        {p.admission_requirements.length === 0 ? <p className="muted">Les conditions officielles ne sont pas encore publiées.</p> : (
          <div className="card admission-card">
            {/* Une seule liste : ce qui est exigé de tous d'abord (prérequis compris), puis les voies
                d'accès selon le parcours, expliquées une seule fois. */}
            <RequirementList items={[...byCategory("prerequisite"), ...byCategory("admission")]} />
          </div>
        )}
      </section>

      <section className="section">
        <h2>Frais de scolarité</h2>
        {p.tuition_fees.length === 0 ? <p className="muted">Les tarifs officiels ne sont pas encore publiés.</p> : (
          <>
            <FeeTable fees={p.tuition_fees} showStudyYear={showStudyYear} />
            {estimate && p.duration_years && p.duration_years > 1 && (
              <p className="estimate">
                Estimation sur {p.duration_years} ans : <strong>{money(estimate.amount, estimate.currency)}</strong> de
                frais de scolarité, hors frais d&apos;inscription et de dossier. Les tarifs des années suivantes
                peuvent évoluer.
              </p>
            )}
          </>
        )}
      </section>

      {p.payment_plans.length > 0 && (
        <section className="section">
          <h2>Modalités de paiement</h2>
          <div className="grid">
            {p.payment_plans.map((plan) => (
              <div className="card stack" key={plan.id}>
                <div className="card-head">
                  <h3>{plan.name}</h3>
                  {plan.discount_percent ? <span className="badge badge-visible">-{plan.discount_percent} %</span> : null}
                </div>
                {plan.description && <p className="muted small" style={{ margin: 0 }}>{plan.description}</p>}
                <ol className="installments">
                  {plan.installments.map((i) => <Step key={i.id ?? i.label} i={i} currency={plan.currency} />)}
                </ol>
                {plan.payment_methods.length > 0 && (
                  <div className="chips">{plan.payment_methods.map((m) => <span key={m} className="tag">{PAYMENT_METHODS[m]}</span>)}</div>
                )}
                {plan.conditions && <p className="small muted" style={{ margin: 0 }}>{plan.conditions}</p>}
                <p className="small muted" style={{ margin: 0 }}>{plan.academic_year} · {validity(plan.valid_from, plan.valid_until)}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      <CurriculumSection data={curriculum.data} />

      <section className="program-apply" aria-labelledby="program-apply-title">
        <div>
          <h2 id="program-apply-title">Candidater à cette formation</h2>
          <p className="muted">La préinscription prend quelques minutes ; votre brouillon est conservé dans votre espace.</p>
        </div>
        <div className="program-apply-actions">
          <Link href={applyHref} className="btn">Commencer ma préinscription</Link>
          <Link href={askHref} className="btn btn-secondary">Poser une question</Link>
        </div>
      </section>

      <p className="muted small program-footnote">Seules les informations publiées et en vigueur à ce jour sont affichées.</p>
      </div>
      </div>
    </>
  );
}

/** Un tableau par public (tarif tunisien / international) : chacun ne lit que les montants qui le concernent. */
function FeeTable({ fees, showStudyYear }: { fees: TuitionFeePublic[]; showStudyYear: boolean }) {
  const currencies = [...new Set(fees.map((fee) => fee.currency))];
  const [currency, setCurrency] = useState(currencies.includes("TND") ? "TND" : currencies[0]);
  const shown = currencies.length > 1 ? fees.filter((fee) => fee.currency === currency) : fees;
  const years = new Set(shown.map((fee) => fee.academic_year));
  const periods = new Set(shown.map((fee) => validity(fee.valid_from, fee.valid_until)));
  const sharedYear = years.size === 1 ? shown[0]?.academic_year : null;
  const sharedPeriod = periods.size === 1 ? validity(shown[0].valid_from, shown[0].valid_until) : null;
  return (
    <>
      {currencies.length > 1 && (
        <div className="segmented fee-audience" role="group" aria-label="Public">
          {currencies.map((code) => (
            <button key={code} type="button" className="segmented-option" aria-pressed={code === currency}
                    onClick={() => setCurrency(code)}>
              {AUDIENCES[code] ?? code} ({code})
            </button>
          ))}
        </div>
      )}
      {(sharedYear || sharedPeriod) && (
        <p className="fee-meta">
          {sharedYear && <>Année universitaire <strong>{sharedYear}</strong></>}
          {sharedYear && sharedPeriod && " · "}
          {sharedPeriod && <>Valable {sharedPeriod}</>}
        </p>
      )}
      <div className="table-wrap" style={{ marginTop: 12 }}>
        <table className="table table-stack fee-table">
          <thead>
            <tr>
              {!sharedYear && <th>Année universitaire</th>}<th>Frais</th>{showStudyYear && <th>Année d&apos;études</th>}
              <th className="num">Montant</th>{!sharedPeriod && <th>Validité</th>}
            </tr>
          </thead>
          <tbody>
            {shown.map((f) => (
              <tr key={f.id}>
                {!sharedYear && <td data-label="Année universitaire">{f.academic_year}</td>}
                <td data-label="Frais">
                  {FEE_TYPES[f.fee_type]}
                  {f.description && f.description !== FEE_TYPES[f.fee_type] && <div className="muted small">{f.description}</div>}
                </td>
                {showStudyYear && <td data-label="Année d'études">{f.study_year ? (f.study_year === 1 ? "1re année" : `${f.study_year}e année`) : "Toutes"}</td>}
                <td data-label="Montant" className="num price">{money(f.amount, f.currency)}</td>
                {!sharedPeriod && <td data-label="Validité" className="small">{validity(f.valid_from, f.valid_until)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return <div className="fact"><dt className="muted small">{label}</dt><dd>{value}</dd></div>;
}

const VISIBLE_REQUIREMENTS = 6;

/** Conditions obligatoires d'abord ; celles qui dépendent du parcours sont expliquées une fois. */
function RequirementList({ items }: { items: AdmissionRequirementPublic[] }) {
  const [all, setAll] = useState(false);
  const required = items.filter((r) => r.is_mandatory);
  const profile = items.filter((r) => !r.is_mandatory);
  const ordered = [...required, ...profile];
  const shown = all ? ordered : ordered.slice(0, VISIBLE_REQUIREMENTS);
  const shownRequired = shown.filter((r) => r.is_mandatory);
  const shownProfile = shown.filter((r) => !r.is_mandatory);
  return (
    <>
      {shownRequired.length > 0 && <ul className="list">{shownRequired.map((r) => <Requirement key={r.id} r={r} />)}</ul>}
      {shownProfile.length > 0 && (
        <>
          <p className="muted small requirement-group">
            {required.length > 0 ? "Selon votre parcours, l'une de ces conditions s'applique aussi :" : "Selon votre parcours, l'une de ces conditions s'applique :"}
          </p>
          <ul className="list">{shownProfile.map((r) => <Requirement key={r.id} r={r} />)}</ul>
        </>
      )}
      {ordered.length > VISIBLE_REQUIREMENTS && (
        <button type="button" className="link-button" onClick={() => setAll((value) => !value)}>
          {all ? "Voir moins" : `Voir les ${ordered.length} conditions`}
        </button>
      )}
    </>
  );
}

function Requirement({ r }: { r: AdmissionRequirementPublic }) {
  return (
    <li>
      <span className="dot" />
      <div>
        <div>{r.description}</div>
        {(r.min_average != null || (r.required_program_id && r.required_program_name)) && (
          <div className="requirement-detail">
            {r.min_average != null && <span>Moyenne minimale : {r.min_average}/20</span>}
            {r.required_program_id && r.required_program_name && (
              <span>Formation requise : <Link href={`/programs/${r.required_program_id}`}>{r.required_program_name}</Link></span>
            )}
          </div>
        )}
        {r.accepted_bac_series && r.accepted_bac_series.length > 0 && (
          <div className="chips" style={{ marginTop: 4 }}>{r.accepted_bac_series.map((s) => <span key={s} className="tag">{s}</span>)}</div>
        )}
      </div>
    </li>
  );
}

function Step({ i, currency }: { i: Installment; currency: string }) {
  return (
    <li className="installment">
      <strong>{i.label}</strong>
      <span>{i.percentage != null ? `${i.percentage} %` : money(i.amount, currency)}</span>
      <span className="muted small">{i.due_date ? `Avant le ${day(i.due_date)}` : i.due_description ?? ""}</span>
    </li>
  );
}

/** Ouvre l'accordéon d'un programme avant que le lien n'y fasse défiler la page. */
function openCurriculum(id: string) {
  document.getElementById(`cursus-${id}`)?.setAttribute("open", "");
}

function CurriculumSection({ data }: { data: ProgramCurriculum | null }) {
  if (!data || data.curricula.length === 0) return null;
  return (
    <section className="section">
      <h2>Programme pédagogique</h2>
      {data.curricula.map((c) => (
        <details key={c.id} id={`cursus-${c.id}`} className="curriculum">
          <summary>
            <h3>{c.specialty_name ?? "Tronc commun"}</h3>
            <span className="muted small">
              {c.academic_year}{c.total_credits ? ` · ${c.total_credits} crédits` : ""} · {c.subjects.length} matière{c.subjects.length > 1 ? "s" : ""}
            </span>
          </summary>
          <div className="table-wrap">
            <table className="table table-stack">
              <thead><tr><th>Année</th><th>Semestre</th><th>Matière</th><th className="num">Crédits</th><th className="num">Coef.</th></tr></thead>
              <tbody>
                {c.subjects.map((s) => (
                  <tr key={s.id}>
                    <td data-label="Année">{s.study_year}</td><td data-label="Semestre">S{s.semester}</td>
                    <td data-label="Matière">{s.subject_name}{!s.is_mandatory && <span className="muted small"> · optionnelle</span>}</td>
                    <td data-label="Crédits" className="num">{s.credits ?? "—"}</td>
                    <td data-label="Coef." className="num">{s.coefficient ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      ))}
    </section>
  );
}

function DetailSkeleton() {
  return (
    <div aria-busy="true" aria-label="Chargement de la formation">
      <span className="skeleton skeleton-line skeleton-short" />
      <span className="skeleton skeleton-heading" />
      <span className="skeleton skeleton-line" />
      <div className="grid">
        {[0, 1, 2, 3].map((i) => <div className="card skeleton-card" key={i}><span className="skeleton skeleton-line" /></div>)}
      </div>
    </div>
  );
}
