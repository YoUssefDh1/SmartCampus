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
import Modal from "@/components/ui/Modal";
import { FEE_TYPES, LANGUAGES, currentAcademicYear, money } from "@/lib/catalog";
import { notifyDossierChanged, openDossierStep } from "@/lib/candidate/dossierEvents";

type DraftForm = {
  program_id: string;
  specialty_id: string;
  academic_year: string;
  phone: string;
  school_level: string;
  declared_average: string;
};

/** Rentrée en cours et suivante : une préinscription ne vise jamais une année déjà passée. */
function yearChoices(now = new Date()): string[] {
  const start = Number(currentAcademicYear(now).slice(0, 4));
  return [0, 1].map((offset) => `${start + offset}-${start + offset + 1}`);
}

const EMPTY_FORM: DraftForm = {
  program_id: "",
  specialty_id: "",
  academic_year: yearChoices()[0],
  phone: "",
  school_level: "",
  declared_average: "",
};

type FieldName = "program_id" | "phone" | "school_level" | "declared_average" | "consent";

/** Erreurs affichées sous chaque champ, dans l'ordre du formulaire. */
function validate(form: DraftForm, consent: boolean): Partial<Record<FieldName, string>> {
  const errors: Partial<Record<FieldName, string>> = {};
  if (!form.program_id) errors.program_id = "Choisissez la formation demandée.";
  const digits = form.phone.replace(/\D/g, "");
  if (!form.phone.trim()) errors.phone = "Indiquez un numéro pour que l'établissement puisse vous joindre.";
  else if (digits.length < 8) errors.phone = "Ce numéro semble incomplet (8 chiffres au moins).";
  if (!form.school_level.trim()) errors.school_level = "Indiquez votre niveau actuel, par exemple « Licence 3 ».";
  if (form.declared_average) {
    const average = Number(form.declared_average);
    if (Number.isNaN(average) || average < 0 || average > 20) errors.declared_average = "La moyenne doit être comprise entre 0 et 20.";
  }
  if (!consent) errors.consent = "Cochez cette case pour pouvoir envoyer votre demande.";
  return errors;
}

const FIELD_ORDER: FieldName[] = ["program_id", "phone", "school_level", "declared_average", "consent"];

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
  const [reviewing, setReviewing] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<FieldName, string>>>({});
  const [sent, setSent] = useState<Preregistration | null>(null);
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
    setSent(null);
    setFieldErrors({});
  }

  function editDraft(draft: PreregistrationDraft) {
    setDraftId(draft.id);
    setForm(toForm(draft));
    setConsent(false);
    setError(null);
    setLocalError(null);
    setMessage(null);
    setSent(null);
    setFieldErrors({});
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

  /** Première étape : le formulaire est valide, on montre un récapitulatif avant l'envoi définitif. */
  function reviewApplication(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocalError(null);
    setMessage(null);
    const errors = validate(form, consent);
    setFieldErrors(errors);
    const first = FIELD_ORDER.find((name) => errors[name]);
    if (first) {
      setLocalError("Certains champs sont à compléter : ils sont signalés ci-dessous.");
      document.getElementById(`prereg-${first}`)?.focus();
      return;
    }
    setReviewing(true);
  }

  async function submitApplication() {
    setReviewing(false);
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
      setSent(submitted);
      notifyDossierChanged();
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
  const specialtyName = specialties.find((item) => item.id === form.specialty_id)?.name
    ?? (form.specialty_id ? selectedDraft?.specialty_name : null);
  const years = yearChoices();

  return (
    <section id="candidate-preregistration" className="candidate-preregistration">
      <div className="page-intro">
        <h2>Ma préinscription</h2>
        <p>
          Choisissez votre formation et complétez vos coordonnées. Vous pouvez enregistrer un
          brouillon à tout moment et l&apos;envoyer quand les champs marqués * sont remplis.
        </p>
      </div>

      {sent && (
        <section className="card prereg-sent" role="status">
          <h3>Votre demande est envoyée</h3>
          <p>
            Préinscription en <strong>{sent.program_name}</strong> pour {sent.academic_year},
            envoyée le {formatDate(sent.created_at)}. L&apos;établissement l&apos;étudiera et vous
            contactera par email.
          </p>
          <p>Prochaine étape : réservez votre entretien d&apos;admission.</p>
          <div className="candidate-preregistration-actions prereg-sent-actions">
            <button className="btn" type="button" onClick={() => openDossierStep("entretien")}>
              Réserver mon entretien
            </button>
          </div>
        </section>
      )}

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
              onSubmit={reviewApplication}
              noValidate
            >
              <h3>Formation et coordonnées</h3>
              <div className="candidate-preregistration-fields">
                <label className="field">
                  Formation choisie *
                  <select
                    required
                    id="prereg-program_id"
                    aria-invalid={fieldErrors.program_id ? true : undefined}
                    aria-describedby={fieldErrors.program_id ? "prereg-program_id-error" : undefined}
                    value={form.program_id}
                    disabled={loadingPrograms || programs.length === 0}
                    onChange={(event) => {
                      setFieldErrors(({ program_id: _, ...rest }) => rest);
                      setForm((current) => ({ ...current, program_id: event.target.value, specialty_id: "" }));
                    }}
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
                  {fieldErrors.program_id && <span id="prereg-program_id-error" className="field-error">{fieldErrors.program_id}</span>}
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
                  <select
                    required
                    value={form.academic_year}
                    onChange={(event) => setForm((current) => ({
                      ...current,
                      academic_year: event.target.value,
                    }))}
                  >
                    {form.academic_year && !years.includes(form.academic_year) && (
                      <option value={form.academic_year}>{form.academic_year}</option>
                    )}
                    {!form.academic_year && <option value="">Choisir l&apos;année</option>}
                    {years.map((year) => (
                      <option key={year} value={year}>Rentrée {year}</option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  Téléphone *
                  <input
                    required
                    type="tel"
                    maxLength={30}
                    autoComplete="tel"
                    id="prereg-phone"
                    aria-invalid={fieldErrors.phone ? true : undefined}
                    aria-describedby={fieldErrors.phone ? "prereg-phone-error" : undefined}
                    value={form.phone}
                    onChange={(event) => {
                      setFieldErrors(({ phone: _, ...rest }) => rest);
                      setForm((current) => ({ ...current, phone: event.target.value }));
                    }}
                  />
                  {fieldErrors.phone && <span id="prereg-phone-error" className="field-error">{fieldErrors.phone}</span>}
                </label>
                <label className="field">
                  Niveau scolaire actuel *
                  <input
                    required
                    maxLength={150}
                    placeholder="Ex. Cycle préparatoire"
                    id="prereg-school_level"
                    aria-invalid={fieldErrors.school_level ? true : undefined}
                    aria-describedby={fieldErrors.school_level ? "prereg-school_level-error" : undefined}
                    value={form.school_level}
                    onChange={(event) => {
                      setFieldErrors(({ school_level: _, ...rest }) => rest);
                      setForm((current) => ({ ...current, school_level: event.target.value }));
                    }}
                  />
                  {fieldErrors.school_level && <span id="prereg-school_level-error" className="field-error">{fieldErrors.school_level}</span>}
                </label>
                <label className="field">
                  Moyenne déclarée (sur 20)
                  <input
                    type="number"
                    min={0}
                    max={20}
                    step="0.01"
                    id="prereg-declared_average"
                    aria-invalid={fieldErrors.declared_average ? true : undefined}
                    aria-describedby={fieldErrors.declared_average ? "prereg-declared_average-error" : undefined}
                    value={form.declared_average}
                    onChange={(event) => {
                      setFieldErrors(({ declared_average: _, ...rest }) => rest);
                      setForm((current) => ({ ...current, declared_average: event.target.value }));
                    }}
                  />
                  {fieldErrors.declared_average && <span id="prereg-declared_average-error" className="field-error">{fieldErrors.declared_average}</span>}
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
                  id="prereg-consent"
                  aria-invalid={fieldErrors.consent ? true : undefined}
                  aria-describedby={fieldErrors.consent ? "prereg-consent-error" : undefined}
                  checked={consent}
                  onChange={(event) => {
                    setFieldErrors(({ consent: _, ...rest }) => rest);
                    setConsent(event.target.checked);
                  }}
                />
                <span>
                  J’accepte le traitement de mes données pour cette demande
                  (<Link href="/confidentialite" target="_blank">comment elles sont utilisées</Link>).
                </span>
              </label>
              {fieldErrors.consent && <p id="prereg-consent-error" className="field-error">{fieldErrors.consent}</p>}
              <p className="muted small">
                Votre accord n&apos;est enregistré qu&apos;au moment de l&apos;envoi.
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
                  {submitting ? "Envoi…" : "Vérifier et envoyer"}
                </button>
              </div>
            </form>
          </section>

          <section className="card candidate-preregistration-list">
            <h3>Mes brouillons</h3>
            {drafts.length === 0 ? (
              <p className="muted small">
                Aucun brouillon. Cliquez sur « Enregistrer le brouillon » pour garder votre saisie et la
                reprendre plus tard.
              </p>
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
              <p className="muted small">
                Vous n&apos;avez encore envoyé aucune demande. Elle apparaîtra ici avec son statut
                d&apos;étude.
              </p>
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

      {reviewing && (
        <Modal title="Vérifiez votre demande" onClose={() => setReviewing(false)} closeOnBackdrop={false}>
          <dl className="prereg-review">
            <div><dt>Formation</dt><dd>{selectedProgram?.name ?? selectedDraft?.program_name ?? "—"}</dd></div>
            {specialtyName && <div><dt>Spécialité</dt><dd>{specialtyName}</dd></div>}
            <div><dt>Rentrée</dt><dd>{form.academic_year}</dd></div>
            <div><dt>Téléphone</dt><dd>{form.phone}</dd></div>
            <div><dt>Niveau actuel</dt><dd>{form.school_level}</dd></div>
            {form.declared_average && <div><dt>Moyenne déclarée</dt><dd>{form.declared_average} / 20</dd></div>}
          </dl>
          <p className="muted small">
            Une fois envoyée, la demande ne peut plus être modifiée. Pour corriger une information
            ensuite, contactez l&apos;établissement.
          </p>
          <div className="candidate-preregistration-actions">
            <button className="btn btn-light" type="button" onClick={() => setReviewing(false)}>
              Corriger
            </button>
            <button className="btn" type="button" onClick={() => void submitApplication()}>
              Envoyer ma demande
            </button>
          </div>
        </Modal>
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
