"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { ApiError } from "@/lib/api/errors";
import {
  authApi,
  candidatePreregistrationApi,
  programsApi,
} from "@/lib/api/services";
import type {
  AuthUser,
  Preregistration,
  PreregistrationDraft,
  PreregistrationDraftInput,
  Program,
  ProgramDetail,
} from "@/types/api";
import ErrorBanner from "@/components/ErrorBanner";
import { FEE_TYPES, LANGUAGES, money } from "@/lib/catalog";

type DraftForm = {
  program_id: string;
  specialty_id: string;
  academic_year: string;
  phone: string;
  school_level: string;
  declared_average: string;
};

const EMPTY_FORM: DraftForm = {
  program_id: "",
  specialty_id: "",
  academic_year: "",
  phone: "",
  school_level: "",
  declared_average: "",
};

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

function toForm(draft: PreregistrationDraft): DraftForm {
  return {
    program_id: draft.program_id ?? "",
    specialty_id: draft.specialty_id ?? "",
    academic_year: draft.academic_year ?? "",
    phone: draft.phone ?? "",
    school_level: draft.school_level ?? "",
    declared_average: draft.declared_average === null ? "" : String(draft.declared_average),
  };
}

function toInput(form: DraftForm): PreregistrationDraftInput {
  return {
    program_id: form.program_id || null,
    specialty_id: form.specialty_id || null,
    academic_year: form.academic_year.trim() || null,
    phone: form.phone.trim() || null,
    school_level: form.school_level.trim() || null,
    declared_average: form.declared_average.trim() ? Number(form.declared_average) : null,
  };
}

async function loadPrograms(): Promise<Program[]> {
  const firstPage = await programsApi.list({ page: 1, size: 100 });
  const remainingPages = await Promise.all(
    Array.from({ length: Math.ceil(firstPage.total / firstPage.size) - 1 }, (_, index) =>
      programsApi.list({ page: index + 2, size: firstPage.size }),
    ),
  );
  return [...firstPage.items, ...remainingPages.flatMap((page) => page.items)];
}

function preregistrationStatusLabel(status: string): string {
  switch (status) {
    case "submitted": return "Soumise";
    case "under_review": return "En cours d’examen";
    case "accepted": return "Acceptée";
    case "rejected": return "Refusée";
    case "enrolled": return "Inscrite";
    case "withdrawn": return "Retirée";
    case "abandoned": return "Abandonnée";
    default: return status;
  }
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("fr-FR").format(new Date(value));
}

export default function CandidatePreregistration() {
  const formElement = useRef<HTMLFormElement>(null);
  const [candidate, setCandidate] = useState<AuthUser | null>(null);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [programDetail, setProgramDetail] = useState<ProgramDetail | null>(null);
  const [drafts, setDrafts] = useState<PreregistrationDraft[]>([]);
  const [submissions, setSubmissions] = useState<Preregistration[]>([]);
  const [form, setForm] = useState<DraftForm>({ ...EMPTY_FORM });
  const [draftId, setDraftId] = useState<string | null>(null);
  const [consent, setConsent] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingPrograms, setLoadingPrograms] = useState(true);
  const [loadingSpecialties, setLoadingSpecialties] = useState(false);
  const [saving, setSaving] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  // Une liste par établissement : avec une vingtaine de formations, le choix reste lisible.
  const programsBySchool = useMemo(() => {
    const groups = new Map<string, Program[]>();
    for (const program of programs) {
      const label = program.institution_name || program.school;
      groups.set(label, [...(groups.get(label) ?? []), program]);
    }
    return [...groups.entries()];
  }, [programs]);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [account, draftPage, submissionPage, programList] = await Promise.all([
          authApi.me(),
          candidatePreregistrationApi.listDrafts(),
          candidatePreregistrationApi.listMine(),
          loadPrograms(),
        ]);
        if (!active) return;
        setCandidate(account);
        setDrafts(draftPage.items);
        setSubmissions(submissionPage.items);
        setPrograms(programList);
      } catch (caught) {
        if (active) setError(toApiError(caught));
      } finally {
        if (active) {
          setLoading(false);
          setLoadingPrograms(false);
        }
      }
    }
    void load();
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    if (!form.program_id) {
      setProgramDetail(null);
      setLoadingSpecialties(false);
      return () => { active = false; };
    }

    async function loadSpecialties() {
      setLoadingSpecialties(true);
      try {
        const detail = await programsApi.get(form.program_id);
        if (active) setProgramDetail(detail);
      } catch (caught) {
        if (active) setError(toApiError(caught));
      } finally {
        if (active) setLoadingSpecialties(false);
      }
    }
    void loadSpecialties();
    return () => { active = false; };
  }, [form.program_id]);

  function startNewDraft() {
    setDraftId(null);
    setForm({ ...EMPTY_FORM });
    setConsent(false);
    setError(null);
    setLocalError(null);
    setMessage(null);
  }

  function editDraft(draft: PreregistrationDraft) {
    setDraftId(draft.id);
    setForm(toForm(draft));
    setConsent(false);
    setError(null);
    setLocalError(null);
    setMessage(null);
  }

  async function persistDraft(showMessage: boolean): Promise<PreregistrationDraft | null> {
    setSaving(true);
    setError(null);
    setLocalError(null);
    setMessage(null);
    try {
      const saved = draftId
        ? await candidatePreregistrationApi.updateDraft(draftId, toInput(form))
        : await candidatePreregistrationApi.createDraft(toInput(form));
      setDraftId(saved.id);
      setDrafts((current) => [saved, ...current.filter((item) => item.id !== saved.id)]);
      if (showMessage) setMessage("Brouillon enregistré.");
      return saved;
    } catch (caught) {
      setError(toApiError(caught));
      return null;
    } finally {
      setSaving(false);
    }
  }

  async function saveDraft() {
    await persistDraft(true);
  }

  async function submitApplication(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocalError(null);
    setMessage(null);
    if (!formElement.current?.reportValidity()) return;
    if (!consent) {
      setLocalError("Veuillez accepter le traitement des données pour soumettre la demande.");
      return;
    }

    const saved = await persistDraft(false);
    if (!saved) return;
    setSubmitting(true);
    try {
      const submitted = await candidatePreregistrationApi.submitDraft(saved.id);
      setSubmissions((current) => [submitted, ...current.filter((item) => item.id !== submitted.id)]);
      setDrafts((current) => current.filter((item) => item.id !== saved.id));
      setDraftId(null);
      setForm({ ...EMPTY_FORM });
      setConsent(false);
      setMessage("Votre préinscription a été soumise.");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setSubmitting(false);
    }
  }

  const selectedDraft = drafts.find((draft) => draft.id === draftId);
  const selectedProgram = programs.find((program) => program.id === form.program_id);
  const detail = programDetail?.id === form.program_id ? programDetail : null;
  const specialties = detail?.specialties ?? [];

  return (
    <section id="candidate-preregistration" className="candidate-preregistration">
      <div className="page-intro">
        <h2>Ma préinscription</h2>
        <p>
          Enregistrez vos informations et la formation choisie. Vous pouvez sauvegarder
          un brouillon incomplet et le soumettre lorsque les champs obligatoires sont remplis.
        </p>
      </div>

      {error && <ErrorBanner error={error} />}
      {message && <p className="candidate-preregistration-message" role="status">{message}</p>}
      {localError && <p className="candidate-preregistration-error" role="alert">{localError}</p>}

      {loading ? (
        <p className="muted small" role="status">Chargement de votre préinscription…</p>
      ) : (
        <>
          <section className="card candidate-preregistration-card">
            <div className="candidate-preregistration-heading">
              <div>
                <h3>Informations du candidat</h3>
                <p className="muted small">Ces informations proviennent de votre compte.</p>
              </div>
              <button className="btn btn-light btn-sm" type="button" onClick={startNewDraft}>
                Nouveau brouillon
              </button>
            </div>
            <div className="candidate-preregistration-identity">
              <p><strong>Nom :</strong> {candidate?.full_name ?? "Non renseigné"}</p>
              <p><strong>Email :</strong> {candidate?.email ?? "Non renseigné"}</p>
            </div>

            <form
              ref={formElement}
              className="candidate-preregistration-form"
              onSubmit={(event) => void submitApplication(event)}
            >
              <h3>Formation et coordonnées</h3>
              <div className="candidate-preregistration-fields">
                <label className="field">
                  Formation choisie *
                  <select
                    required
                    value={form.program_id}
                    disabled={loadingPrograms || programs.length === 0}
                    onChange={(event) => setForm((current) => ({
                      ...current,
                      program_id: event.target.value,
                      specialty_id: "",
                    }))}
                  >
                    <option value="">
                      {loadingPrograms ? "Chargement des formations…" : "Sélectionner une formation"}
                    </option>
                    {form.program_id && !selectedProgram && (
                      <option value={form.program_id}>
                        {selectedDraft?.program_name ?? "Formation inactive ou indisponible"}
                      </option>
                    )}
                    {programsBySchool.map(([school, items]) => (
                      <optgroup key={school} label={school}>
                        {items.map((program) => (
                          <option key={program.id} value={program.id}>
                            {program.name} ({program.level})
                          </option>
                        ))}
                      </optgroup>
                    ))}
                  </select>
                </label>
                <label className="field">
                  Spécialité
                  <select
                    value={form.specialty_id}
                    disabled={!form.program_id || loadingSpecialties || specialties.length === 0}
                    onChange={(event) => setForm((current) => ({
                      ...current,
                      specialty_id: event.target.value,
                    }))}
                  >
                    <option value="">
                      {loadingSpecialties ? "Chargement des spécialités…" : "Tronc commun / aucune"}
                    </option>
                    {form.specialty_id && !specialties.some((item) => item.id === form.specialty_id) && (
                      <option value={form.specialty_id}>
                        {selectedDraft?.specialty_name ?? "Spécialité indisponible"}
                      </option>
                    )}
                    {specialties.map((specialty) => (
                      <option key={specialty.id} value={specialty.id}>{specialty.name}</option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  Année académique *
                  <input
                    required
                    pattern="[0-9]{4}-[0-9]{4}"
                    placeholder="2026-2027"
                    value={form.academic_year}
                    onChange={(event) => setForm((current) => ({
                      ...current,
                      academic_year: event.target.value,
                    }))}
                  />
                </label>
                <label className="field">
                  Téléphone *
                  <input
                    required
                    type="tel"
                    maxLength={30}
                    autoComplete="tel"
                    value={form.phone}
                    onChange={(event) => setForm((current) => ({
                      ...current,
                      phone: event.target.value,
                    }))}
                  />
                </label>
                <label className="field">
                  Niveau scolaire actuel *
                  <input
                    required
                    maxLength={150}
                    placeholder="Ex. Cycle préparatoire"
                    value={form.school_level}
                    onChange={(event) => setForm((current) => ({
                      ...current,
                      school_level: event.target.value,
                    }))}
                  />
                </label>
                <label className="field">
                  Moyenne déclarée (sur 20)
                  <input
                    type="number"
                    min={0}
                    max={20}
                    step="0.01"
                    value={form.declared_average}
                    onChange={(event) => setForm((current) => ({
                      ...current,
                      declared_average: event.target.value,
                    }))}
                  />
                </label>
              </div>
              {programs.length === 0 && !loadingPrograms && (
                <p className="candidate-preregistration-note" role="status">
                  Aucune formation active n’est disponible pour le moment. Vous pouvez sauvegarder
                  un brouillon et le compléter plus tard.
                </p>
              )}
              {selectedProgram && <ProgramSummary program={selectedProgram} detail={detail} />}
              <label className="check candidate-preregistration-consent">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(event) => setConsent(event.target.checked)}
                />
                J’accepte le traitement de mes données pour cette demande.
              </label>
              <p className="muted small">
                Le consentement est enregistré uniquement au moment de la soumission.
              </p>
              <div className="candidate-preregistration-actions">
                <button
                  className="btn btn-light"
                  type="button"
                  disabled={saving || submitting}
                  onClick={() => void saveDraft()}
                >
                  {saving ? "Enregistrement…" : "Enregistrer le brouillon"}
                </button>
                <button className="btn" type="submit" disabled={saving || submitting}>
                  {submitting ? "Soumission…" : "Soumettre la demande"}
                </button>
              </div>
            </form>
          </section>

          <section className="card candidate-preregistration-list">
            <h3>Mes brouillons</h3>
            {drafts.length === 0 ? (
              <p className="muted small">Aucun brouillon enregistré.</p>
            ) : (
              <ul>
                {drafts.map((draft) => (
                  <li key={draft.id}>
                    <span>
                      <strong>{draft.program_name ?? "Formation non choisie"}</strong>
                      {" · "}{draft.academic_year ?? "Année à préciser"}
                      {" · Modifié le "}{formatDate(draft.updated_at)}
                    </span>
                    <button
                      className="btn btn-light btn-sm"
                      type="button"
                      onClick={() => editDraft(draft)}
                    >
                      {draftId === draft.id ? "Brouillon ouvert" : "Modifier"}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card candidate-preregistration-list">
            <h3>Mes demandes soumises</h3>
            {submissions.length === 0 ? (
              <p className="muted small">Aucune demande soumise pour le moment.</p>
            ) : (
              <ul>
                {submissions.map((submission) => (
                  <li key={submission.id}>
                    <span>
                      <strong>{submission.program_name}</strong>
                      {" · "}{submission.academic_year}
                      {" · "}{preregistrationStatusLabel(submission.status)}
                      {" · "}{formatDate(submission.created_at)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </section>
  );
}

/** Ce que le candidat doit savoir avant de soumettre : conditions et frais officiels de la formation choisie. */
function ProgramSummary({ program, detail }: { program: Program; detail: ProgramDetail | null }) {
  const facts = [
    program.institution_name || program.school,
    program.level,
    program.duration_years ? `${program.duration_years} an${program.duration_years > 1 ? "s" : ""}` : null,
    (program.teaching_languages ?? []).map((code) => LANGUAGES[code] ?? code).join(", ") || null,
  ].filter(Boolean);
  const requirements = detail?.admission_requirements ?? [];
  const fees = detail?.tuition_fees ?? [];
  return (
    <section className="prereg-program-summary" aria-label="Formation choisie">
      <div className="prereg-program-summary-head">
        <strong>{program.name}</strong>
        <span className="muted small">{facts.join(" · ")}</span>
      </div>
      {!detail ? (
        <p className="muted small" role="status">Chargement des conditions…</p>
      ) : (
        <>
          {requirements.length > 0 && (
            <div>
              <h4>Conditions d’admission</h4>
              <ul>
                {requirements.slice(0, 5).map((requirement) => (
                  <li key={requirement.id}>
                    {requirement.description}
                    {!requirement.is_mandatory && <span className="muted"> (selon le profil)</span>}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div>
            <h4>Frais</h4>
            {fees.length > 0 ? (
              <ul>
                {fees.map((fee) => (
                  <li key={fee.id}>
                    {FEE_TYPES[fee.fee_type]}{fee.study_year === 1 ? " (1re année)" : ""} :{" "}
                    <strong>{money(fee.amount, fee.currency)}</strong>
                    {fee.description && <span className="muted"> — {fee.description}</span>}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted small">
                Frais non publiés par l’établissement : ils vous seront communiqués lors du traitement de votre demande.
              </p>
            )}
          </div>
        </>
      )}
      <Link href={`/programs/${program.id}`} className="prereg-program-summary-link" target="_blank" rel="noopener">
        Voir la fiche complète de la formation
      </Link>
    </section>
  );
}
