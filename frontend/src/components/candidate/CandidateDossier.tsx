"use client";
// Espace candidat : le dossier en 5 étapes, une seule ouverte à la fois. Le candidat voit
// toujours où en est sa demande, ce qui est verrouillé et pourquoi, et quoi faire ensuite.
import Link from "next/link";
import { useCallback, useEffect, useState, type ComponentType } from "react";
import CandidateAppointments from "@/components/candidate/CandidateAppointments";
import CandidateDecision from "@/components/candidate/CandidateDecision";
import CandidateDocuments from "@/components/candidate/CandidateDocuments";
import CandidateEquivalenceComparison from "@/components/candidate/CandidateEquivalenceComparison";
import CandidatePreregistration from "@/components/candidate/CandidatePreregistration";
import ErrorBanner from "@/components/ErrorBanner";
import { SchoolLogo } from "@/components/SchoolMark";
import { ApiError } from "@/lib/api/errors";
import { onDossierChanged, openDossierStep } from "@/lib/candidate/dossierEvents";
import { BOOKABLE, FINAL_STATUSES, LIVE_STATUSES, preregStatusLabel } from "@/lib/candidate/status";
import { appointmentsApi, candidateDocumentsApi, candidateEquivalenceApi, candidatePreregistrationApi, programsApi } from "@/lib/api/services";
import { useSession } from "@/lib/auth/useSession";
import { SCHOOLS, schoolBrand } from "@/lib/schools";
import type { Appointment, Preregistration } from "@/types/api";

type StepId = "documents" | "pre-analyse" | "preinscription" | "entretien" | "decision";
type StepState = "done" | "current" | "todo" | "optional" | "locked" | "attention" | "skip";

// La formation d'abord : tout le reste du dossier (relevés, pré-analyse, entretien) s'y rapporte.
const STEPS: { id: StepId; label: string; Component: ComponentType }[] = [
  { id: "preinscription", label: "Préinscription", Component: CandidatePreregistration },
  { id: "documents", label: "Documents", Component: CandidateDocuments },
  { id: "pre-analyse", label: "Pré-analyse", Component: CandidateEquivalenceComparison },
  { id: "entretien", label: "Entretien", Component: CandidateAppointments },
  { id: "decision", label: "Décision", Component: CandidateDecision },
];

interface Progress {
  documents: number;
  reports: number;
  request: Preregistration | null;   // dernière demande encore vivante
  appointment: Appointment | null;   // prochain entretien en attente ou confirmé
  interviewDone: boolean;
  /** La formation demandée est un cycle ingénieur (seul concerné par la pré-analyse) ; null : inconnu. */
  engineering: boolean | null;
  /** Sigle de l'école de la formation demandée (« IIT », « ISB ») ; null : pas encore de demande. */
  school: string | null;
}

function formatWhen(value: string) {
  return new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })
    .format(new Date(value));
}

interface NextAction { step: StepId; title: string; text: string; cta: string | null }

function nextAction(progress: Progress): NextAction {
  const request = progress.request;
  if (!request) {
    return { step: "preinscription", title: "Choisissez votre formation et envoyez votre préinscription",
      text: "Quelques informations suffisent ; votre brouillon est enregistré au fil de la saisie.", cta: "Remplir ma préinscription" };
  }
  if (request.status === "complement_required") {
    return { step: "documents", title: "L'établissement attend un complément",
      text: request.decision_comment ? `« ${request.decision_comment} »` : "Ajoutez les pièces demandées à votre dossier.",
      cta: "Ajouter un document" };
  }
  if (request.status === "accepted" || request.status === "enrolled") {
    return { step: "decision", title: "Félicitations, votre admission est acceptée",
      text: "L'établissement vous contactera pour finaliser votre inscription.", cta: "Voir la décision" };
  }
  if (request.status === "rejected") {
    return { step: "decision", title: "Votre demande n'a pas été retenue",
      text: "Consultez le motif indiqué par l'établissement.", cta: "Voir la décision" };
  }
  if (progress.documents === 0 && !FINAL_STATUSES.includes(request.status)) {
    return { step: "documents", title: "Déposez votre relevé de notes",
      text: "Le responsable de la formation en a besoin pour étudier votre demande.", cta: "Déposer un document" };
  }
  if (request.status === "interviewed" || progress.interviewDone) {
    return { step: "decision", title: "Entretien passé : décision en cours",
      text: "L'établissement étudie votre dossier. Vous serez prévenu dès qu'une décision est prise.", cta: null };
  }
  const appointment = progress.appointment;
  if (!appointment && BOOKABLE.includes(request.status)) {
    return { step: "entretien", title: "Réservez votre entretien",
      text: "Votre préinscription est envoyée. Choisissez maintenant un créneau d'entretien.", cta: "Choisir un créneau" };
  }
  if (appointment?.status === "proposed") {
    return { step: "entretien", title: "Confirmez votre entretien",
      text: `Créneau réservé le ${formatWhen(appointment.starts_at)} : confirmez-le pour le garder.`, cta: "Confirmer l'entretien" };
  }
  if (appointment) {
    return { step: "entretien", title: "Votre entretien est confirmé",
      text: `Rendez-vous le ${formatWhen(appointment.starts_at)}${appointment.location_or_link ? ` · ${appointment.location_or_link}` : ""}.`,
      cta: null };
  }
  return { step: "decision", title: preregStatusLabel(request.status), text: "Suivez l'avancement de votre demande.", cta: null };
}

function stepStates(progress: Progress): Record<StepId, StepState> {
  const request = progress.request;
  const status = request?.status;
  const decided = !!status && FINAL_STATUSES.includes(status);
  const interviewed = status === "interviewed" || progress.interviewDone;
  return {
    documents: status === "complement_required" ? "attention" : progress.documents > 0 ? "done" : "todo",
    "pre-analyse": progress.reports > 0 ? "done" : request && progress.engineering === false ? "skip" : "optional",
    preinscription: request ? "done" : "todo",
    entretien: !request ? "locked"
      : decided || interviewed || progress.appointment?.status === "confirmed" ? "done"
      : progress.appointment ? "current"
      : status && BOOKABLE.includes(status) ? "todo" : "locked",
    decision: !request ? "locked" : decided ? "done" : "current",
  };
}

const STATE_TEXT: Record<StepState, string> = {
  done: "Terminé", current: "En cours", todo: "À faire", optional: "Facultatif",
  locked: "Après la préinscription", attention: "Complément demandé", skip: "Non concerné",
};

function stateText(id: StepId, state: StepState, progress: Progress): string {
  if (id === "decision" && state === "current") return "En attente";
  if (id === "decision" && state === "done") return preregStatusLabel(progress.request!.status);
  if (id === "entretien" && state === "locked" && progress.request) return "Indisponible";
  return STATE_TEXT[state];
}

function readStep(): StepId | null {
  const hash = typeof window === "undefined" ? "" : window.location.hash.slice(1);
  return STEPS.some((step) => step.id === hash) ? (hash as StepId) : null;
}

export default function CandidateDossier() {
  const session = useSession();
  const [progress, setProgress] = useState<Progress | null>(null);
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [step, setStep] = useState<StepId | null>(null);

  const load = useCallback(async () => {
    try {
      const [documents, reports, requests, appointments, engineering] = await Promise.all([
        candidateDocumentsApi.list(1, 1),
        candidateEquivalenceApi.listMine(1, 1),
        candidatePreregistrationApi.listMine(1, 20),
        appointmentsApi.listMine(),
        programsApi.list({ cycle: "engineering", size: 100 }).catch(() => null),
      ]);
      const request = requests.items.find((item) => LIVE_STATUSES.includes(item.status)) ?? null;
      const program = request ? await programsApi.get(request.program_id).catch(() => null) : null;
      const ofRequest = appointments.items.filter((item) => !request || item.preregistration_id === request.id);
      const active = ofRequest
        .filter((item) => item.status === "proposed" || item.status === "confirmed")
        .sort((a, b) => a.starts_at.localeCompare(b.starts_at))[0] ?? null;
      setProgress({
        documents: documents.total,
        reports: reports.total,
        request,
        appointment: active,
        interviewDone: ofRequest.some((item) => item.status === "completed"),
        engineering: request && engineering ? engineering.items.some((item) => item.id === request.program_id) : null,
        school: program?.school ?? null,
      });
      setLoadError(null);
    } catch (caught) {
      // Un échec de chargement n'est pas un dossier vide : on le dit, et on propose de réessayer.
      setLoadError(caught instanceof ApiError ? caught : new ApiError(0, "UNKNOWN", "Votre dossier n'a pas pu être chargé."));
    }
  }, []);

  useEffect(() => {
    void load();
    return onDossierChanged(() => void load());
  }, [load]);

  useEffect(() => {
    const sync = () => setStep(readStep());
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  const action = progress ? nextAction(progress) : null;
  const states = progress ? stepStates(progress) : null;
  // Sans étape choisie, on ouvre celle de la prochaine action.
  const active = step ?? action?.step ?? "documents";
  const Active = STEPS.find((item) => item.id === active)!.Component;
  const firstName = session?.user.full_name.trim().split(/\s+/)[0] ?? "";
  const onActionStep = action?.step === active;
  const activeIndex = STEPS.findIndex((item) => item.id === active);
  const doneCount = states ? STEPS.filter((item) => states[item.id] === "done").length : 0;
  // Sur la préinscription pas encore envoyée, l'introduction de la section dit déjà quoi faire :
  // le bandeau « prochaine étape » la répéterait.
  const showNextBanner = !!action && onActionStep && !(action.step === "preinscription" && !progress?.request);

  return (
    <div className="dossier">
      <div className="page-intro">
        <h1>Mon dossier</h1>
        <p>
          {firstName ? `${firstName}, voici` : "Voici"} où en est votre candidature
          {progress?.request ? <> en <strong>{progress.request.program_name}</strong></> : null}.
        </p>
      </div>

      {loadError && !progress ? (
        <ErrorBanner error={loadError} onRetry={() => void load()} />
      ) : (
        <nav className="dossier-steps" aria-label="Étapes du dossier">
          <p className="dossier-steps-current" aria-hidden="true">
            Vous consultez : <strong>{STEPS[activeIndex].label}</strong>
            {progress && <> · {doneCount} étape{doneCount > 1 ? "s" : ""} terminée{doneCount > 1 ? "s" : ""} sur {STEPS.length}</>}
          </p>
          <ol>
            {STEPS.map((item, index) => {
              const state = states?.[item.id];
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    className={`dossier-step dossier-step-${state ?? "todo"}${active === item.id ? " dossier-step-open" : ""}`}
                    aria-current={active === item.id ? "step" : undefined}
                    onClick={() => openDossierStep(item.id)}
                  >
                    <span className="dossier-step-index" aria-hidden="true">
                      {state === "done" ? (
                        <svg viewBox="0 0 16 16" fill="none"><path d="m3.5 8.5 3 3 6-7" /></svg>
                      ) : state === "locked" || state === "skip" ? (
                        <svg viewBox="0 0 16 16" fill="none"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5" /><path d="M5.5 7V5.5a2.5 2.5 0 0 1 5 0V7" /></svg>
                      ) : index + 1}
                    </span>
                    <span className="dossier-step-text">
                      <span className="dossier-step-label">{item.label}</span>
                      <span className="dossier-step-state">{state && progress ? stateText(item.id, state, progress) : " "}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ol>
        </nav>
      )}

      {loadError && progress && <ErrorBanner error={loadError} onRetry={() => void load()} />}

      {action && (showNextBanner ? (
        <section className={`dossier-next${action.cta ? "" : " dossier-next-done"}`} aria-label="Prochaine étape">
          <div>
            <h2>{action.title}</h2>
            <p>{action.text}</p>
          </div>
        </section>
      ) : onActionStep ? null : (
        <p className="dossier-next-link">
          Prochaine étape : <strong>{action.title}</strong>
          {action.cta && (
            <>
              {" · "}
              <button type="button" className="link-button" onClick={() => openDossierStep(action.step)}>
                {action.cta}
              </button>
            </>
          )}
        </p>
      ))}

      <div className="dossier-panel" id={`etape-${active}`}>
        {active === "entretien" && states?.entretien === "locked" ? (
          <section className="card empty-action">
            <h2>Mon entretien</h2>
            <p>
              {progress?.request
                ? `Votre demande est au statut « ${preregStatusLabel(progress.request.status)} » : la réservation d'un entretien n'est pas ouverte à cette étape.`
                : "Les créneaux d'entretien s'ouvrent dès que votre préinscription est envoyée. La prochaine étape est indiquée ci-dessus."}
            </p>
          </section>
        ) : (
          <Active />
        )}
      </div>

      <DossierHelp school={progress?.school ?? null} />
    </div>
  );
}

/**
 * Aide toujours visible au bas du dossier : qui contacter (l'école de la formation demandée, ou les
 * deux tant qu'aucune demande n'est envoyée), les termes du parcours, et l'assistant.
 */
function DossierHelp({ school }: { school: string | null }) {
  const brand = schoolBrand(school);
  const contacts = brand ? [brand] : SCHOOLS;
  return (
    <section className="dossier-help" aria-labelledby="dossier-help-title">
      <div className="dossier-help-intro">
        <h2 id="dossier-help-title">Une question sur votre dossier ?</h2>
        <p className="muted">
          {brand
            ? <>Le service des admissions de l&apos;{brand.code} répond aux questions sur votre demande.</>
            : <>Chaque établissement répond aux questions sur ses formations.</>}
          {" "}Pour une question générale, <Link href="/chat" className="inline-link">demandez à l&apos;assistant</Link>.
        </p>
        <details className="dossier-help-terms">
          <summary>Les termes du dossier</summary>
          <dl>
            <dt>Pré-analyse</dt>
            <dd>Comparaison facultative des matières de votre relevé avec le programme officiel d&apos;un cycle ingénieur. Elle aide le responsable, elle ne décide pas de l&apos;admission.</dd>
            <dt>Tronc commun</dt>
            <dd>Les premières années communes à tous, avant le choix d&apos;une spécialité.</dd>
            <dt>Complément</dt>
            <dd>Une pièce ou une précision que l&apos;établissement vous demande avant de décider.</dd>
          </dl>
        </details>
      </div>
      <ul className="dossier-help-contacts">
        {contacts.map((contact) => (
          <li key={contact.code}>
            <SchoolLogo code={contact.code} height={40} />
            <a href={`mailto:${contact.email}`}>{contact.email}</a>
            <a href={`tel:${contact.tel}`}>{contact.phone}</a>
          </li>
        ))}
      </ul>
    </section>
  );
}
