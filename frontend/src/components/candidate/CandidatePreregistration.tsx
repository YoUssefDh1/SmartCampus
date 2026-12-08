"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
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
import { preregStatusLabel } from "@/lib/candidate/status";
import { formatDay } from "@/lib/dates";
import { reviewDelayText } from "@/lib/candidate/status";
import RequestTimeline from "@/components/candidate/RequestTimeline";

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

/** Niveaux proposés : une liste évite les saisies que l'établissement ne sait pas lire. */
const LEVELS = [
  "Baccalauréat en cours",
  "Baccalauréat obtenu",
  "Cycle préparatoire",
  "Licence 1",
  "Licence 2",
  "Licence 3",
  "Licence obtenue",
  "Master",
  "Diplôme d'ingénieur",
];
const OTHER_LEVEL = "__other";
const PHONE_PREFIX = "+216";

const EMPTY_FORM: DraftForm = {
  program_id: "",
  specialty_id: "",
  academic_year: yearChoices()[0],
  phone: "",
  school_level: "",
  declared_average: "",
};

const AUTOSAVE_MS = 800;

type FieldName = "program_id" | "phone" | "school_level" | "declared_average" | "consent";

/** Numéro saisi sans indicatif : on ajoute celui de la Tunisie. */
function withPrefix(value: string): string {
  const trimmed = value.trim();
  if (!trimmed) return "";
  return trimmed.startsWith("+") ? trimmed : `${PHONE_PREFIX} ${trimmed}`;
}

function localPart(phone: string): string {
  return phone.startsWith(PHONE_PREFIX) ? phone.slice(PHONE_PREFIX.length).trim() : phone;
}

/** Erreurs affichées sous chaque champ, dans l'ordre du formulaire. */
function validate(form: DraftForm, consent: boolean): Partial<Record<FieldName, string>> {
  const errors: Partial<Record<FieldName, string>> = {};
  if (!form.program_id) errors.program_id = "Choisissez la formation demandée.";
  const tunisian = form.phone.startsWith(PHONE_PREFIX);
  const digits = (tunisian ? localPart(form.phone) : form.phone).replace(/\D/g, "");
  if (!form.phone.trim()) errors.phone = "Indiquez un numéro pour que l'établissement puisse vous joindre.";
  else if (tunisian && digits.length !== 8) errors.phone = "Un numéro tunisien compte 8 chiffres, par exemple 20 123 456.";
  else if (!tunisian && digits.length < 8) errors.phone = "Ce numéro semble incomplet.";
  if (!form.school_level.trim()) errors.school_level = "Indiquez votre niveau actuel.";
  if (form.declared_average) {
    const average = toAverage(form.declared_average);
    if (Number.isNaN(average) || average < 0 || average > 20) errors.declared_average = "La moyenne doit être comprise entre 0 et 20.";
  }
  if (!consent) errors.consent = "Cochez cette case pour pouvoir envoyer votre demande.";
  return errors;
}

/** « 14,56 » comme « 14.56 » : la virgule est le séparateur attendu en français. */
function toAverage(value: string): number {
  const cleaned = value.trim().replace(",", ".");
  return /^\d{1,2}(\.\d{0,2})?$/.test(cleaned) ? Number(cleaned) : Number.NaN;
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
    declared_average: draft.declared_average === null ? "" : String(draft.declared_average).replace(".", ","),
  };
}

function toInput(form: DraftForm): PreregistrationDraftInput {
  return {
    program_id: form.program_id || null,
    specialty_id: form.specialty_id || null,
    academic_year: form.academic_year.trim() || null,
    phone: form.phone.trim() || null,
    school_level: form.school_level.trim() || null,
    declared_average: form.declared_average.trim() && !Number.isNaN(toAverage(form.declared_average)) ? toAverage(form.declared_average) : null,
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

/** Formation demandée depuis sa fiche (« Candidater à cette formation » : ?program=<id>). */
function requestedProgram(): string | null {
  if (typeof window === "undefined") return null;
  return new URLSearchParams(window.location.search).get("program");
}

function clock(date: Date): string {
  return new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" }).format(date);
}

type SaveState = { kind: "idle" } | { kind: "saving" } | { kind: "saved"; at: Date } | { kind: "error" };

export default function CandidatePreregistration() {
  const [candidate, setCandidate] = useState<AuthUser | null>(null);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [programDetail, setProgramDetail] = useState<ProgramDetail | null>(null);
  const [drafts, setDrafts] = useState<PreregistrationDraft[]>([]);
  const [submissions, setSubmissions] = useState<Preregistration[]>([]);
  const [form, setForm] = useState<DraftForm>({ ...EMPTY_FORM });
  const [draftId, setDraftId] = useState<string | null>(null);
  const [consent, setConsent] = useState(false);
  const [otherLevel, setOtherLevel] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingSpecialties, setLoadingSpecialties] = useState(false);
  const [saveState, setSaveState] = useState<SaveState>({ kind: "idle" });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const [reviewing, setReviewing] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<FieldName, string>>>({});
  const [sent, setSent] = useState<Preregistration | null>(null);

  // Enregistrement automatique : une sauvegarde à la fois, toujours avec la dernière saisie.
  const formRef = useRef(form);
  const draftIdRef = useRef<string | null>(null);
  const dirty = useRef(false);
  const queue = useRef<Promise<PreregistrationDraft | null>>(Promise.resolve(null));
  formRef.current = form;
  draftIdRef.current = draftId;

  const programsBySchool = useMemo(() => {
    const groups = new Map<string, Program[]>();
    for (const program of programs) {
      const label = program.institution_name || program.school;
      groups.set(label, [...(groups.get(label) ?? []), program]);
    }
    return [...groups.entries()];
  }, [programs]);

  const openDraft = useCallback((draft: PreregistrationDraft) => {
    dirty.current = false;
    setDraftId(draft.id);
    setForm(toForm(draft));
    setOtherLevel(!!draft.school_level && !LEVELS.includes(draft.school_level));
    setConsent(false);
    setError(null);
    setLocalError(null);
    setSent(null);
    setFieldErrors({});
    setSaveState({ kind: "idle" });
  }, []);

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
        // La formation choisie sur sa fiche est reprise ; sinon on rouvre le dernier brouillon.
        const wanted = requestedProgram();
        const wantedDraft = wanted ? draftPage.items.find((item) => item.program_id === wanted) : undefined;
        if (wantedDraft) openDraft(wantedDraft);
        else if (wanted && programList.some((program) => program.id === wanted)) {
          dirty.current = true;
          setForm((current) => ({ ...current, program_id: wanted, specialty_id: "" }));
        } else if (draftPage.items[0]) openDraft(draftPage.items[0]);
      } catch (caught) {
        if (active) setError(toApiError(caught));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => { active = false; };
  }, [openDraft]);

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

  const persistDraft = useCallback((): Promise<PreregistrationDraft | null> => {
    queue.current = queue.current.then(async () => {
      dirty.current = false;
      setSaveState({ kind: "saving" });
      try {
        const id = draftIdRef.current;
        const input = toInput(formRef.current);
        const saved = id
          ? await candidatePreregistrationApi.updateDraft(id, input)
          : await candidatePreregistrationApi.createDraft(input);
        draftIdRef.current = saved.id;
        setDraftId(saved.id);
        setDrafts((current) => [saved, ...current.filter((item) => item.id !== saved.id)]);
        setSaveState({ kind: "saved", at: new Date() });
        return saved;
      } catch (caught) {
        setSaveState({ kind: "error" });
        setError(toApiError(caught));
        return null;
      }
    });
    return queue.current;
  }, []);

  useEffect(() => {
    if (!dirty.current) return;
    if (!form.program_id && !draftIdRef.current) return;
    const timer = window.setTimeout(() => void persistDraft(), AUTOSAVE_MS);
    return () => window.clearTimeout(timer);
  }, [form, persistDraft]);

  function update(changes: Partial<DraftForm>, field?: FieldName) {
    dirty.current = true;
    if (field) setFieldErrors(({ [field]: _, ...rest }) => rest);
    setForm((current) => ({ ...current, ...changes }));
  }

  function chooseProgram(programId: string) {
    // Un brouillon par formation : choisir une formation déjà commencée rouvre son brouillon.
    const existing = drafts.find((item) => item.program_id === programId && item.id !== draftId);
    if (existing) {
      openDraft(existing);
      return;
    }
    update({ program_id: programId, specialty_id: "" }, "program_id");
  }

  /** Première étape : le formulaire est valide, on montre un récapitulatif avant l'envoi définitif. */
  function reviewApplication(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocalError(null);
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
    const saved = await persistDraft();
    if (!saved) return;
    setSubmitting(true);
    try {
      const submitted = await candidatePreregistrationApi.submitDraft(saved.id);
      setSubmissions((current) => [submitted, ...current.filter((item) => item.id !== submitted.id)]);
      setDrafts((current) => current.filter((item) => item.id !== saved.id));
      dirty.current = false;
      setDraftId(null);
      setForm({ ...EMPTY_FORM });
      setOtherLevel(false);
      setConsent(false);
      setSaveState({ kind: "idle" });
      setSent(submitted);
      notifyDossierChanged();
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setSubmitting(false);
    }
  }

  const selectedDraft = drafts.find((draft) => draft.id === draftId);
  const otherDrafts = drafts.filter((draft) => draft.id !== draftId);
  const selectedProgram = programs.find((program) => program.id === form.program_id);
  const detail = programDetail?.id === form.program_id ? programDetail : null;
  const specialties = detail?.specialties ?? [];
  const specialtyName = specialties.find((item) => item.id === form.specialty_id)?.name
    ?? (form.specialty_id ? selectedDraft?.specialty_name : null);
  const years = yearChoices();
  const levelChoice = otherLevel ? OTHER_LEVEL : form.school_level;
  const prefixed = !form.phone || form.phone.startsWith(PHONE_PREFIX);
  // Sans formation, rien n'est enregistré : on le dit dès que le candidat a commencé à saisir.
  const unsavedInput = !form.program_id && !draftId && !!(form.phone || form.school_level || form.declared_average);

  return (
    <section id="candidate-preregistration" className="candidate-preregistration">
      <div className="page-intro">
        <h2>Ma préinscription</h2>
        <p>
          Choisissez votre formation, puis complétez vos coordonnées. Dès que la formation est choisie,
          votre brouillon est enregistré automatiquement : vous pourrez revenir le terminer plus tard.
        </p>
      </div>

      {sent && (
        <section className="card prereg-sent" role="status">
          <h3>Votre demande est envoyée</h3>
          <p>
            Préinscription en <strong>{sent.program_name}</strong> pour {sent.academic_year},
            envoyée le {formatDay(sent.created_at)}. {reviewDelayText()}
          </p>
          <RequestTimeline status={sent.status} />
          <p>Prochaine étape : réservez votre entretien d&apos;admission.</p>
          <div className="candidate-preregistration-actions prereg-sent-actions">
            <button className="btn" type="button" onClick={() => openDossierStep("entretien")}>
              Réserver mon entretien
            </button>
          </div>
        </section>
      )}

      {error && <ErrorBanner error={error} />}
      {localError && <p className="candidate-preregistration-error" role="alert">{localError}</p>}

      {loading ? (
        <p className="muted small loading-status" role="status">Chargement de votre préinscription…</p>
      ) : (
        <>
          <section className="card candidate-preregistration-card">
            <p className="candidate-preregistration-identity">
              Demande au nom de <strong>{candidate?.full_name ?? "Non renseigné"}</strong>
              {candidate?.email && <> · <span className="muted">{candidate.email}</span></>}
            </p>

            <form
              className="candidate-preregistration-form"
              onSubmit={reviewApplication}
              noValidate
            >
              <div className="candidate-preregistration-heading">
                <h3>Formation et coordonnées</h3>
                <span className={`autosave autosave-${saveState.kind}`} role="status" aria-live="polite">
                  {saveState.kind === "saving" && "Enregistrement…"}
                  {saveState.kind === "saved" && `Brouillon enregistré à ${clock(saveState.at)}`}
                  {saveState.kind === "error" && "Brouillon non enregistré"}
                  {saveState.kind === "idle" && unsavedInput && "Pas encore enregistré : choisissez la formation"}
                </span>
              </div>
              <div className="candidate-preregistration-fields">
                <label className="field">
                  Formation choisie *
                  <select
                    required
                    id="prereg-program_id"
                    aria-invalid={fieldErrors.program_id ? true : undefined}
                    aria-describedby={fieldErrors.program_id ? "prereg-program_id-error" : undefined}
                    value={form.program_id}
                    disabled={programs.length === 0}
                    onChange={(event) => chooseProgram(event.target.value)}
                  >
                    <option value="">Sélectionner une formation</option>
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
                    aria-describedby="prereg-specialty-hint"
                    onChange={(event) => update({ specialty_id: event.target.value })}
                  >
                    <option value="">
                      {!form.program_id ? "Choisissez d'abord la formation"
                        : loadingSpecialties ? "Chargement des spécialités…"
                        : specialties.length > 0 ? "Pas encore de spécialité (tronc commun)"
                        : "Tronc commun (sans spécialité)"}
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
                  <span id="prereg-specialty-hint" className="hint">
                    {specialties.length > 0
                      ? `Cette formation propose ${specialties.length} spécialité${specialties.length > 1 ? "s" : ""}. Choisissez-en une si vous savez déjà laquelle ; sinon, le tronc commun regroupe les premières années communes.`
                      : "Le tronc commun regroupe les premières années, avant le choix d'une spécialité."}
                  </span>
                </label>
                <label className="field">
                  Année académique *
                  <select
                    required
                    value={form.academic_year}
                    onChange={(event) => update({ academic_year: event.target.value })}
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
                <div className="field">
                  <label htmlFor="prereg-phone">Téléphone *</label>
                  <div className={`input-prefix${prefixed ? "" : " input-prefix-none"}`}>
                    {prefixed && <span aria-hidden="true">{PHONE_PREFIX}</span>}
                    <input
                      required
                      type="tel"
                      inputMode="tel"
                      maxLength={30}
                      autoComplete="tel-national"
                      id="prereg-phone"
                      aria-invalid={fieldErrors.phone ? true : undefined}
                      aria-describedby={["prereg-phone-hint", fieldErrors.phone && "prereg-phone-error"].filter(Boolean).join(" ")}
                      value={localPart(form.phone)}
                      onChange={(event) => update({ phone: withPrefix(event.target.value) }, "phone")}
                    />
                  </div>
                  <span id="prereg-phone-hint" className="hint">Par exemple 20 123 456. Pour un numéro étranger, tapez + puis l&apos;indicatif du pays.</span>
                  {fieldErrors.phone && <span id="prereg-phone-error" className="field-error">{fieldErrors.phone}</span>}
                </div>
                <div className="field">
                  <label htmlFor="prereg-school_level">Niveau scolaire actuel *</label>
                  <select
                    required
                    id="prereg-school_level"
                    aria-invalid={fieldErrors.school_level ? true : undefined}
                    aria-describedby={fieldErrors.school_level ? "prereg-school_level-error" : undefined}
                    value={levelChoice}
                    onChange={(event) => {
                      const value = event.target.value;
                      setOtherLevel(value === OTHER_LEVEL);
                      update({ school_level: value === OTHER_LEVEL ? "" : value }, "school_level");
                    }}
                  >
                    <option value="">Choisir votre niveau</option>
                    {LEVELS.map((level) => <option key={level} value={level}>{level}</option>)}
                    <option value={OTHER_LEVEL}>Autre (à préciser)</option>
                  </select>
                  {otherLevel && (
                    <input
                      className="field-follow"
                      maxLength={150}
                      aria-label="Précisez votre niveau"
                      placeholder="Précisez votre niveau"
                      value={form.school_level}
                      onChange={(event) => update({ school_level: event.target.value }, "school_level")}
                    />
                  )}
                  {fieldErrors.school_level && <span id="prereg-school_level-error" className="field-error">{fieldErrors.school_level}</span>}
                </div>
                <label className="field">
                  Moyenne déclarée (sur 20)
                  <input
                    type="text"
                    inputMode="decimal"
                    autoComplete="off"
                    maxLength={5}
                    id="prereg-declared_average"
                    aria-invalid={fieldErrors.declared_average ? true : undefined}
                    aria-describedby={["prereg-average-hint", fieldErrors.declared_average && "prereg-declared_average-error"].filter(Boolean).join(" ")}
                    value={form.declared_average}
                    onChange={(event) => update({ declared_average: event.target.value }, "declared_average")}
                  />
                  <span id="prereg-average-hint" className="hint">Facultatif. Par exemple 14,56.</span>
                  {fieldErrors.declared_average && <span id="prereg-declared_average-error" className="field-error">{fieldErrors.declared_average}</span>}
                </label>
              </div>
              {programs.length === 0 && (
                <p className="candidate-preregistration-note" role="status">
                  Aucune formation n&apos;est ouverte aux préinscriptions pour le moment. Revenez bientôt.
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
                  <span className="hint candidate-preregistration-consent-hint">Ce consentement est demandé à chaque envoi.</span>
                </span>
              </label>
              {fieldErrors.consent && <p id="prereg-consent-error" className="field-error">{fieldErrors.consent}</p>}
              <div className="candidate-preregistration-actions prereg-actions-sticky">
                <button className="btn" type="submit" disabled={submitting || saveState.kind === "saving" && !draftId}>
                  {submitting ? "Envoi…" : "Vérifier et envoyer"}
                </button>
              </div>
            </form>
          </section>

          {otherDrafts.length > 0 && (
            <section className="card candidate-preregistration-list">
              <h3>Autres demandes commencées</h3>
              <ul>
                {otherDrafts.map((draft) => (
                  <li key={draft.id}>
                    <span>
                      <strong>{draft.program_name ?? "Formation non choisie"}</strong>
                      {" · "}{draft.academic_year ?? "Année à préciser"}
                      {" · modifiée le "}{formatDay(draft.updated_at)}
                    </span>
                    <button className="btn btn-light btn-sm" type="button" onClick={() => openDraft(draft)}>
                      Reprendre
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {submissions.length > 0 && (
            <section className="card candidate-preregistration-list">
              <h3>Mes demandes envoyées</h3>
              <ul>
                {submissions.map((submission) => (
                  <li key={submission.id}>
                    <span>
                      <strong>{submission.program_name}</strong>
                      {" · "}{submission.academic_year}
                      {" · "}{preregStatusLabel(submission.status)}
                    </span>
                    <button className="btn btn-light btn-sm" type="button" onClick={() => openDossierStep("decision")}>
                      Suivre
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}

      {reviewing && (
        <Modal title="Vérifiez votre demande" onClose={() => setReviewing(false)} closeOnBackdrop={false}>
          <dl className="prereg-review">
            <div><dt>Formation</dt><dd>{selectedProgram?.name ?? selectedDraft?.program_name ?? "—"}</dd></div>
            <div><dt>Spécialité</dt><dd>{specialtyName ?? "Tronc commun"}</dd></div>
            <div><dt>Rentrée</dt><dd>{form.academic_year}</dd></div>
            <div><dt>Téléphone</dt><dd>{form.phone}</dd></div>
            <div><dt>Niveau actuel</dt><dd>{form.school_level}</dd></div>
            {form.declared_average && <div><dt>Moyenne déclarée</dt><dd>{form.declared_average.replace(".", ",")} / 20</dd></div>}
          </dl>
          <p className="muted small">
            Une fois envoyée, la demande ne peut plus être modifiée. Vous pourrez la retirer tant
            qu&apos;aucune décision n&apos;est prise.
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

const VISIBLE_REQUIREMENTS = 4;

/** Ce que le candidat doit savoir avant de soumettre : conditions et frais officiels de la formation choisie. */
function ProgramSummary({ program, detail }: { program: Program; detail: ProgramDetail | null }) {
  const [allRequirements, setAllRequirements] = useState(false);
  const facts = [
    program.institution_name || program.school,
    program.level,
    program.duration_years ? `${program.duration_years} an${program.duration_years > 1 ? "s" : ""}` : null,
    (program.teaching_languages ?? []).map((code) => LANGUAGES[code] ?? code).join(", ") || null,
  ].filter(Boolean);
  // Conditions obligatoires d'abord, celles qui dépendent du profil ensuite.
  const requirements = [...(detail?.admission_requirements ?? [])]
    .sort((a, b) => Number(b.is_mandatory) - Number(a.is_mandatory));
  const shown = allRequirements ? requirements : requirements.slice(0, VISIBLE_REQUIREMENTS);
  const required = shown.filter((item) => item.is_mandatory);
  const profile = shown.filter((item) => !item.is_mandatory);
  const fees = detail?.tuition_fees ?? [];
  return (
    <section className="prereg-program-summary" aria-label="Résumé de la formation">
      <div className="prereg-program-summary-head">
        <strong>{program.name}</strong>
        <span className="muted small">{facts.join(" · ")}</span>
      </div>
      {!detail ? (
        <p className="muted small loading-status" role="status">Chargement des conditions…</p>
      ) : (
        <>
          {requirements.length > 0 && (
            <div>
              <h4>Conditions d’admission</h4>
              {required.length > 0 && (
                <ul>{required.map((item) => <li key={item.id}>{item.description}</li>)}</ul>
              )}
              {profile.length > 0 && (
                <>
                  <p className="muted small prereg-requirement-group">Selon votre parcours, l&apos;une de ces conditions s&apos;applique :</p>
                  <ul>{profile.map((item) => <li key={item.id}>{item.description}</li>)}</ul>
                </>
              )}
              {requirements.length > VISIBLE_REQUIREMENTS && (
                <button type="button" className="link-button small" onClick={() => setAllRequirements((value) => !value)}>
                  {allRequirements ? "Voir moins" : `Voir les ${requirements.length} conditions`}
                </button>
              )}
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
