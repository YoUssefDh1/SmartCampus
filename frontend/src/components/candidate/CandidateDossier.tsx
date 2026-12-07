"use client";
// Espace candidat : le dossier en 4 étapes, une seule ouverte à la fois, avec la prochaine action
// mise en avant. Le candidat sait toujours où il en est et quoi faire ensuite.
import { useCallback, useEffect, useState, type ComponentType } from "react";
import CandidateAppointments from "@/components/candidate/CandidateAppointments";
import CandidateDocuments from "@/components/candidate/CandidateDocuments";
import CandidateEquivalenceComparison from "@/components/candidate/CandidateEquivalenceComparison";
import CandidatePreregistration from "@/components/candidate/CandidatePreregistration";
import { onDossierChanged, openDossierStep } from "@/lib/candidate/dossierEvents";
import { appointmentsApi, candidateDocumentsApi, candidateEquivalenceApi, candidatePreregistrationApi } from "@/lib/api/services";
import { useSession } from "@/lib/auth/useSession";
import type { Appointment } from "@/types/api";

type StepId = "documents" | "pre-analyse" | "preinscription" | "entretien";
type StepState = "done" | "current" | "todo" | "optional";

const STEPS: { id: StepId; label: string; Component: ComponentType }[] = [
  { id: "documents", label: "Documents", Component: CandidateDocuments },
  { id: "pre-analyse", label: "Pré-analyse", Component: CandidateEquivalenceComparison },
  { id: "preinscription", label: "Préinscription", Component: CandidatePreregistration },
  { id: "entretien", label: "Entretien", Component: CandidateAppointments },
];

interface Progress {
  documents: number;
  reports: number;
  submitted: number;
  appointment: Appointment | null;
}

function formatWhen(value: string) {
  return new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })
    .format(new Date(value));
}

function nextAction(progress: Progress): { step: StepId; title: string; text: string; cta: string | null } {
  if (progress.submitted === 0 && progress.documents === 0) {
    return { step: "documents", title: "Commencez par déposer votre relevé de notes",
      text: "Il servira à la pré-analyse de vos matières et à l'étude de votre demande.", cta: "Déposer un document" };
  }
  if (progress.submitted === 0) {
    return { step: "preinscription", title: "Envoyez votre préinscription",
      text: "Choisissez votre formation, complétez vos coordonnées et soumettez votre demande.", cta: "Remplir ma préinscription" };
  }
  const appointment = progress.appointment;
  if (!appointment) {
    return { step: "entretien", title: "Réservez votre entretien",
      text: "Votre préinscription est envoyée. Choisissez maintenant un créneau d'entretien.", cta: "Choisir un créneau" };
  }
  if (appointment.status === "proposed") {
    return { step: "entretien", title: "Confirmez votre entretien",
      text: `Créneau réservé le ${formatWhen(appointment.starts_at)} : confirmez-le pour le garder.`, cta: "Confirmer l'entretien" };
  }
  return { step: "entretien", title: "Votre entretien est confirmé",
    text: `Rendez-vous le ${formatWhen(appointment.starts_at)}${appointment.location_or_link ? ` · ${appointment.location_or_link}` : ""}.`,
    cta: null };
}

function stepStates(progress: Progress): Record<StepId, StepState> {
  return {
    documents: progress.documents > 0 ? "done" : "todo",
    "pre-analyse": progress.reports > 0 ? "done" : "optional",
    preinscription: progress.submitted > 0 ? "done" : "todo",
    entretien: progress.appointment?.status === "confirmed" ? "done" : progress.appointment ? "current" : "todo",
  };
}

const STATE_TEXT: Record<StepState, string> = {
  done: "Terminé", current: "En cours", todo: "À faire", optional: "Facultatif",
};

function readStep(): StepId | null {
  const hash = typeof window === "undefined" ? "" : window.location.hash.slice(1);
  return STEPS.some((step) => step.id === hash) ? (hash as StepId) : null;
}

export default function CandidateDossier() {
  const session = useSession();
  const [progress, setProgress] = useState<Progress | null>(null);
  const [step, setStep] = useState<StepId | null>(null);

  const load = useCallback(async () => {
    try {
      const [documents, reports, submitted, appointments] = await Promise.all([
        candidateDocumentsApi.list(1, 1),
        candidateEquivalenceApi.listMine(1, 1),
        candidatePreregistrationApi.listMine(1, 1),
        appointmentsApi.listMine(),
      ]);
      const active = appointments.items
        .filter((item) => item.status === "proposed" || item.status === "confirmed")
        .sort((a, b) => a.starts_at.localeCompare(b.starts_at))[0] ?? null;
      setProgress({ documents: documents.total, reports: reports.total, submitted: submitted.total, appointment: active });
    } catch {
      setProgress((current) => current ?? { documents: 0, reports: 0, submitted: 0, appointment: null });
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

  return (
    <div className="dossier">
      <div className="page-intro">
        <h1>Mon dossier</h1>
        <p>{firstName ? `${firstName}, voici` : "Voici"} où en est votre candidature.</p>
      </div>

      <nav className="dossier-steps" aria-label="Étapes du dossier">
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
                    ) : index + 1}
                  </span>
                  <span className="dossier-step-text">
                    <span className="dossier-step-label">{item.label}</span>
                    <span className="dossier-step-state">{state ? STATE_TEXT[state] : " "}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      </nav>

      {action && (
        <section className={`dossier-next${action.cta ? "" : " dossier-next-done"}`} aria-label="Prochaine étape">
          <div>
            <h2>{action.title}</h2>
            <p>{action.text}</p>
          </div>
          {action.cta && active !== action.step && (
            <button className="btn" type="button" onClick={() => openDossierStep(action.step)}>{action.cta}</button>
          )}
        </section>
      )}

      <div className="dossier-panel" id={`etape-${active}`}>
        <Active />
      </div>
    </div>
  );
}
