// Statuts d'une préinscription, dits du point de vue du candidat (et repris côté personnel).
import type { PreregistrationStatus } from "@/types/api";

export const PREREG_STATUS: Record<PreregistrationStatus, { label: string; tone: "neutral" | "info" | "warn" | "ok" | "bad" }> = {
  submitted: { label: "Envoyée, en attente d'étude", tone: "info" },
  qcm_completed: { label: "Envoyée, en attente d'étude", tone: "info" },
  validated: { label: "Dossier recevable", tone: "ok" },
  interview_scheduled: { label: "Entretien programmé", tone: "info" },
  interviewed: { label: "Entretien passé, décision en cours", tone: "info" },
  complement_required: { label: "Complément demandé", tone: "warn" },
  accepted: { label: "Admission acceptée", tone: "ok" },
  rejected: { label: "Demande non retenue", tone: "bad" },
  enrolled: { label: "Inscrit", tone: "ok" },
  withdrawn: { label: "Retirée", tone: "neutral" },
  abandoned: { label: "Abandonnée", tone: "neutral" },
};

export function preregStatusLabel(status: string): string {
  return PREREG_STATUS[status as PreregistrationStatus]?.label ?? status;
}

export function preregStatusTone(status: string): string {
  return PREREG_STATUS[status as PreregistrationStatus]?.tone ?? "neutral";
}

/** Demande encore vivante : ni retirée, ni close. */
export const LIVE_STATUSES: PreregistrationStatus[] = [
  "submitted", "qcm_completed", "validated", "interview_scheduled", "interviewed", "complement_required",
  "accepted", "enrolled",
];

/** Le candidat peut retirer sa demande tant qu'aucune décision finale n'est prise. */
export const WITHDRAWABLE: PreregistrationStatus[] = [
  "submitted", "qcm_completed", "validated", "interview_scheduled", "complement_required",
];

/** Un entretien peut être réservé à ces étapes (même règle que le backend). */
export const BOOKABLE: PreregistrationStatus[] = ["submitted", "qcm_completed", "validated", "interview_scheduled"];

export const FINAL_STATUSES: PreregistrationStatus[] = ["accepted", "rejected", "enrolled"];

/**
 * Délai de réponse annoncé au candidat. Réglé par l'établissement (NEXT_PUBLIC_REVIEW_DELAY_DAYS) :
 * sans valeur, on ne promet pas de délai.
 */
export function reviewDelayText(): string {
  const days = Number(process.env.NEXT_PUBLIC_REVIEW_DELAY_DAYS);
  return Number.isInteger(days) && days > 0
    ? `Réponse habituelle sous ${days} jours ouvrés ; vous serez prévenu par e-mail et ici.`
    : "Vous serez prévenu par e-mail et ici à chaque étape.";
}

/** Étapes d'une demande, telles que le candidat les vit. */
export const TIMELINE: { key: string; label: string; reached: PreregistrationStatus[] }[] = [
  { key: "sent", label: "Envoyée", reached: ["submitted", "qcm_completed", "validated", "interview_scheduled", "interviewed", "complement_required", "accepted", "rejected", "enrolled"] },
  { key: "review", label: "Étudiée", reached: ["validated", "interview_scheduled", "interviewed", "accepted", "rejected", "enrolled"] },
  { key: "interview", label: "Entretien", reached: ["interviewed", "accepted", "enrolled"] },
  { key: "decision", label: "Décision", reached: ["accepted", "rejected", "enrolled"] },
];
