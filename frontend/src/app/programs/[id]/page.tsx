"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import ErrorBanner from "@/components/ErrorBanner";
import { programsApi } from "@/lib/api/services";
import { useApi } from "@/lib/api/useApi";
import {
  FEE_TYPES, LANGUAGES, PAYMENT_METHODS, REQUIREMENT_CATEGORIES, REQUIREMENT_KINDS, day, money, validity,
} from "@/lib/catalog";
import type { AdmissionRequirementPublic, Installment, ProgramCurriculum, TuitionFeePublic } from "@/types/api";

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

export default function ProgramDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: p, error, loading, reload } = useApi(() => programsApi.get(id), [id]);
  const curriculum = useApi(() => programsApi.curriculum(id), [id]);

  if (loading) return <DetailSkeleton />;
  if (error || !p) return (<><Link href="/programs" className="back">← Toutes les formations</Link>{error && <ErrorBanner error={error} onRetry={reload} />}</>);

  const byCategory = (cat: string) => p.admission_requirements.filter((r) => r.category === cat);
  const showStudyYear = p.tuition_fees.some((f) => f.study_year != null);
  const estimate = tuitionEstimate(p.tuition_fees, p.duration_years);
  const askHref = `/chat?q=${encodeURIComponent(`À propos de la formation « ${p.name} » (${p.school}) : `)}`;

  return (
    <>
      <Link href="/programs" className="back">← Toutes les formations</Link>
      <div className="hero program-hero">
        <div>
          <div className="row"><span className="tag">{p.school}</span><span className="tag">{p.level}</span></div>
          <h1 style={{ marginTop: 8 }}>{p.name}</h1>
          {p.institution_name && p.institution_name !== p.school && <p className="muted" style={{ margin: 0 }}>{p.institution_name}</p>}
          <Link href={askHref} className="btn btn-secondary program-ask">Poser une question sur cette formation</Link>
        </div>
        {p.tuition_from != null && (
          <div className="program-price">
            <div className="muted small">Frais de scolarité à partir de</div>
            <div className="kpi">{money(p.tuition_from, p.tuition_currency ?? "TND")}</div>
            <div className="muted small">1re année, à titre indicatif</div>
          </div>
        )}
      </div>

      <dl className="facts">
        <Info label="Durée" value={p.duration_years ? `${p.duration_years} an${p.duration_years > 1 ? "s" : ""}` : "—"} />
        <Info label="Diplôme" value={p.degree ?? "—"} />
        <Info label="Capacité d'accueil" value={p.capacity != null ? `${p.capacity} places` : "—"} />
        <Info label="Langues d'enseignement" value={p.teaching_languages.map((l) => LANGUAGES[l] ?? l).join(", ") || "—"} />
      </dl>

      {p.description && <section className="section"><h2>Présentation</h2><p className="prose">{p.description}</p></section>}
      {p.career_outcomes && <section className="section"><h2>Débouchés</h2><p className="prose">{p.career_outcomes}</p></section>}

      {p.specialties.length > 0 && (
        <section className="section">
          <h2>Spécialités</h2>
          <div className="grid">
            {p.specialties.map((s) => (
              <div className="card" key={s.id}><h3>{s.name}</h3>{s.description && <p className="muted small">{s.description}</p>}</div>
            ))}
          </div>
        </section>
      )}

      <section className="section">
        <h2>Conditions d&apos;admission</h2>
        {p.admission_requirements.length === 0 && <p className="muted">Les conditions officielles ne sont pas encore publiées.</p>}
        <div className="grid">
          {(["admission", "prerequisite"] as const).map((cat) => byCategory(cat).length > 0 && (
            <div className="card" key={cat}>
              <h3 className="card-subtitle">{cat === "admission" ? "Critères" : REQUIREMENT_CATEGORIES[cat]}</h3>
              <ul className="list">{byCategory(cat).map((r) => <Requirement key={r.id} r={r} />)}</ul>
            </div>
          ))}
        </div>
      </section>

      <section className="section">
        <h2>Frais de scolarité</h2>
        {p.tuition_fees.length === 0 ? <p className="muted">Les tarifs officiels ne sont pas encore publiés.</p> : (
          <>
            <div className="table-wrap" style={{ marginTop: 12 }}>
              <table className="table table-stack">
                <thead>
                  <tr>
                    <th>Année universitaire</th><th>Frais</th>{showStudyYear && <th>Année d&apos;études</th>}
                    <th className="num">Montant</th><th>Validité</th>
                  </tr>
                </thead>
                <tbody>
                  {p.tuition_fees.map((f) => (
                    <tr key={f.id}>
                      <td data-label="Année universitaire">{f.academic_year}</td>
                      <td data-label="Frais">
                        {FEE_TYPES[f.fee_type]}
                        {f.description && f.description !== FEE_TYPES[f.fee_type] && <div className="muted small">{f.description}</div>}
                      </td>
                      {showStudyYear && <td data-label="Année d'études">{f.study_year ? (f.study_year === 1 ? "1re année" : `${f.study_year}e année`) : "Toutes"}</td>}
                      <td data-label="Montant" className="num price">{money(f.amount, f.currency)}</td>
                      <td data-label="Validité" className="small">{validity(f.valid_from, f.valid_until)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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

      <div className="program-footer">
        <p className="muted small">Seules les informations publiées et en vigueur à ce jour sont affichées.</p>
        <Link href={askHref} className="btn btn-secondary btn-sm">Poser une question sur cette formation</Link>
      </div>
    </>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return <div className="fact"><dt className="muted small">{label}</dt><dd>{value}</dd></div>;
}

function Requirement({ r }: { r: AdmissionRequirementPublic }) {
  return (
    <li>
      <span className="dot" />
      <div>
        <div>{r.description}{!r.is_mandatory && <span className="muted small"> (selon le profil)</span>}</div>
        <div className="muted small">
          {REQUIREMENT_KINDS[r.kind]}
          {r.min_average != null && ` · ${r.min_average}/20 minimum`}
          {r.required_program_id && r.required_program_name && <> · <Link className="back" href={`/programs/${r.required_program_id}`}>{r.required_program_name}</Link></>}
        </div>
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

function CurriculumSection({ data }: { data: ProgramCurriculum | null }) {
  if (!data || data.curricula.length === 0) return null;
  return (
    <section className="section">
      <h2>Programme pédagogique</h2>
      {data.curricula.map((c) => (
        <details key={c.id} className="curriculum">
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
