"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError } from "@/lib/api/errors";
import { appointmentsApi } from "@/lib/api/services";
import type { Appointment, AppointmentDossier, InterviewAssessment, InterviewSlot } from "@/types/api";
import ErrorBanner from "@/components/ErrorBanner";
import Modal from "@/components/ui/Modal";
import BackLink from "@/components/manager/BackLink";
import { formatDay, formatSlot } from "@/lib/dates";
import { formatGrade, formatPhone } from "@/lib/format";
import { notifyError } from "@/components/ui/Snackbar";

const ASSESSMENTS: { value: InterviewAssessment; label: string; hint: string }[] = [
  { value: "favorable", label: "Favorable", hint: "Le profil correspond à la formation." },
  { value: "reserved", label: "Réservé", hint: "Des points restent à vérifier." },
  { value: "unfavorable", label: "Défavorable", hint: "Le profil ne correspond pas." },
];
/** Délai pendant lequel l'issue peut être annulée (même règle que le serveur). */
const UNDO_MS = 10 * 60_000;

/** Date en toutes lettres sous le champ : le sélecteur du navigateur suit parfois une autre langue. */
function longDay(value: string): string {
  if (!value) return "";
  const date = new Date(`${value}T12:00:00`);
  return Number.isNaN(date.getTime()) ? "" : new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(date);
}

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

const DURATIONS = [30, 45, 60, 90];
const REPEATS = [0, 1, 2, 3, 4, 6, 8];

/**
 * Créneaux d'une plage : de l'heure de début jusqu'à l'heure de fin (facultative), découpée selon la
 * durée, puis répétée chaque semaine. Sans heure de fin, un seul créneau par jour.
 */
function slotTimes(day: string, time: string, minutes: number, weeks: number, until = "") {
  if (!day || !time) return [];
  const slots: { starts_at: string; ends_at: string }[] = [];
  for (let week = 0; week <= weeks; week += 1) {
    const start = new Date(`${day}T${time}`);
    start.setDate(start.getDate() + week * 7);
    const limit = until ? new Date(`${day}T${until}`) : null;
    limit?.setDate(limit.getDate() + week * 7);
    let cursor = start;
    do {
      const end = new Date(cursor.getTime() + minutes * 60_000);
      if (limit && end > limit) break;
      slots.push({ starts_at: cursor.toISOString(), ends_at: end.toISOString() });
      cursor = end;
    } while (limit && slots.length < 200);
  }
  return slots;
}

function pad(value: number) {
  return String(value).padStart(2, "0");
}

/** Valeurs des champs date / heure / durée pour un créneau existant (heure locale). */
function slotFields(slot: InterviewSlot) {
  const start = new Date(slot.starts_at);
  return {
    day: `${start.getFullYear()}-${pad(start.getMonth() + 1)}-${pad(start.getDate())}`,
    time: `${pad(start.getHours())}:${pad(start.getMinutes())}`,
    duration: Math.round((new Date(slot.ends_at).getTime() - start.getTime()) / 60_000),
    location: slot.location_or_link ?? "",
  };
}

function statusLabel(status: Appointment["status"]): string {
  switch (status) {
    case "proposed": return "À confirmer";
    case "confirmed": return "Confirmé";
    case "cancelled": return "Annulé";
    case "completed": return "Terminé";
    case "no_show": return "Absence constatée";
  }
}

const PREREGISTRATION_STATUS: Record<string, string> = {
  submitted: "Envoyée", qcm_completed: "QCM passé", validated: "Validée", interview_scheduled: "Entretien prévu",
  interviewed: "Entretien passé", complement_required: "Complément demandé", accepted: "Acceptée",
  rejected: "Refusée", enrolled: "Inscrit", withdrawn: "Retirée", abandoned: "Abandonnée",
};
const DOC_TYPES: Record<string, string> = {
  transcript: "Relevé de notes", subject_description: "Descriptif de matières", identity: "Pièce d'identité", other: "Autre",
};
const REPORT_STATUS: Record<string, string> = { to_review: "À examiner", validated: "Validé", refused: "Refusé" };

type Cancel = { appointment: Appointment; reason: string; error: boolean };
type Outcome = { appointment: Appointment; status: "completed" | "no_show"; assessment: InterviewAssessment | null; comment: string; error: boolean };
type SlotEdit = { slot: InterviewSlot; day: string; time: string; duration: number; location: string };

export default function InterviewerAppointments() {
  const [slots, setSlots] = useState<InterviewSlot[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [day, setDay] = useState("");
  const [time, setTime] = useState("");
  const [duration, setDuration] = useState(60);
  const [repeat, setRepeat] = useState(0);
  const [until, setUntil] = useState("");
  const [locationOrLink, setLocationOrLink] = useState("");
  const [cancelling, setCancelling] = useState<Cancel | null>(null);
  const [editing, setEditing] = useState<SlotEdit | null>(null);
  const [deleting, setDeleting] = useState<InterviewSlot | null>(null);
  const [dossier, setDossier] = useState<{ appointment: Appointment; data: AppointmentDossier | null } | null>(null);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [outcomeForm, setOutcomeForm] = useState<Outcome | null>(null);
  const [undoable, setUndoable] = useState<Appointment | null>(null);

  const reload = useCallback(async (showLoading = false) => {
    if (showLoading) setLoading(true);
    setError(null);
    try {
      const [slotPage, appointmentPage] = await Promise.all([
        appointmentsApi.listSlots(),
        appointmentsApi.listMine(),
      ]);
      setSlots(slotPage.items);
      setAppointments(appointmentPage.items);
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      if (showLoading) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload(true);
    // Retour sur l'onglet : les nouvelles réservations apparaissent sans bouton « Actualiser ».
    const refresh = () => { if (document.visibilityState === "visible") void reload(); };
    document.addEventListener("visibilitychange", refresh);
    return () => document.removeEventListener("visibilitychange", refresh);
  }, [reload]);

  // Le bouton « Annuler » disparaît quand le serveur ne l'accepterait plus.
  useEffect(() => {
    if (!undoable) return;
    const timer = window.setTimeout(() => setUndoable(null), UNDO_MS);
    return () => window.clearTimeout(timer);
  }, [undoable]);

  /** Action sur le serveur, puis message et rechargement ; les erreurs vont dans la bannière. */
  async function run(action: () => Promise<unknown>, success: string) {
    setWorking(true);
    setError(null);
    setMessage(null);
    setUndoable(null);
    try {
      await action();
      setMessage(success);
      await reload();
      return true;
    } catch (caught) {
      const error = toApiError(caught);
      setError(error);
      notifyError(error);
      return false;
    } finally {
      setWorking(false);
    }
  }

  async function createSlot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocalError(null);
    setMessage(null);
    const times = slotTimes(day, time, duration, repeat, until);
    if (times.length === 0) {
      setLocalError("La plage est plus courte qu'un créneau : reculez l'heure de fin ou réduisez la durée.");
      return;
    }
    if (new Date(times[0].starts_at) <= new Date()) {
      setLocalError("Choisissez une date et une heure à venir.");
      return;
    }
    const done = await run(async () => {
      for (const slot of times) {
        await appointmentsApi.createSlot({ ...slot, location_or_link: locationOrLink.trim() || null });
      }
    }, times.length > 1 ? `${times.length} créneaux ajoutés à vos disponibilités.` : "Créneau ajouté à vos disponibilités.");
    if (done) {
      setDay("");
      setTime("");
      setUntil("");
      setRepeat(0);
    }
  }

  async function saveSlot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editing) return;
    const [times] = slotTimes(editing.day, editing.time, editing.duration, 0);
    const edit = editing;
    setEditing(null);
    await run(() => appointmentsApi.updateSlot(edit.slot.id, {
      ...times, location_or_link: edit.location.trim() || null,
    }), "Créneau modifié.");
  }

  async function deleteSlot(slot: InterviewSlot) {
    setDeleting(null);
    await run(() => appointmentsApi.deleteSlot(slot.id), "Créneau supprimé.");
  }

  async function confirm(appointment: Appointment) {
    await run(() => appointmentsApi.update(appointment.id, { status: "confirmed" }), "Rendez-vous confirmé.");
  }

  async function cancel() {
    if (!cancelling) return;
    if (!cancelling.reason.trim()) {
      setCancelling({ ...cancelling, error: true });
      document.getElementById("cancel-reason")?.focus();
      return;
    }
    const { appointment, reason } = cancelling;
    setCancelling(null);
    await run(() => appointmentsApi.update(appointment.id, { status: "cancelled", reason: reason.trim() }),
      appointment.status === "proposed" ? "Demande refusée." : "Rendez-vous annulé.");
  }

  async function saveOutcome() {
    if (!outcomeForm) return;
    if (outcomeForm.status === "completed" && !outcomeForm.assessment) {
      setOutcomeForm({ ...outcomeForm, error: true });
      document.querySelector<HTMLInputElement>('input[name="assessment"]')?.focus();
      return;
    }
    const { appointment, status, assessment, comment } = outcomeForm;
    setOutcomeForm(null);
    const done = await run(() => appointmentsApi.update(appointment.id, {
      status,
      ...(status === "completed" && assessment ? { assessment } : {}),
      ...(comment.trim() ? { comment: comment.trim() } : {}),
    }), status === "completed" ? "Entretien marqué comme passé, avis transmis au responsable." : "Absence enregistrée.");
    if (done) setUndoable(appointment);
  }

  async function undoOutcome() {
    if (!undoable) return;
    const appointment = undoable;
    setUndoable(null);
    await run(() => appointmentsApi.undoOutcome(appointment.id), "Issue annulée : l'entretien est de nouveau à clôturer.");
  }

  async function openDossier(appointment: Appointment) {
    setDossier({ appointment, data: null });
    try {
      const data = await appointmentsApi.dossier(appointment.id);
      setDossier((current) => current?.appointment.id === appointment.id ? { appointment, data } : current);
    } catch (caught) {
      setDossier(null);
      setError(toApiError(caught));
    }
  }

  const now = Date.now();
  const pending = appointments.filter((item) => item.status === "proposed");
  const agenda = appointments.filter((item) => item.status === "confirmed")
    .sort((a, b) => a.starts_at.localeCompare(b.starts_at));
  const history = appointments.filter((item) => item.status !== "proposed" && item.status !== "confirmed");
  const freeSlots = slots.filter((slot) => slot.is_available);
  // Nombre de créneaux que le formulaire va créer, pour le libellé du bouton.
  const planned = Math.max(1, slotTimes(day, time, duration, repeat, until).length || (repeat + 1));
  const pendingCount = pending.length;
  const freeCount = freeSlots.length;
  const nextInterview = agenda.find((item) => new Date(item.ends_at).getTime() > now) ?? null;

  function renderAppointment(appointment: Appointment) {
    const started = new Date(appointment.starts_at).getTime() <= now;
    return (
      <li key={appointment.id}>
        <div>
          <strong>{appointment.candidate_name}</strong>
          {" · "}{appointment.program_name}
          <p className="muted small">
            {formatSlot(appointment.starts_at, appointment.ends_at)} · <a href={`mailto:${appointment.candidate_email}`}>{appointment.candidate_email}</a>
          </p>
          <span className={`appointment-status appointment-status-${appointment.status}`}>
            {statusLabel(appointment.status)}
          </span>
          {appointment.status === "cancelled" && appointment.cancellation_reason && (
            <p className="muted small">Motif : {appointment.cancellation_reason}</p>
          )}
          {appointment.assessment && (
            <p className="muted small">Votre avis : {ASSESSMENTS.find((item) => item.value === appointment.assessment)?.label}</p>
          )}
        </div>
        <div className="candidate-appointment-actions">
          <button className="btn btn-light" type="button" onClick={() => void openDossier(appointment)}>
            Voir le dossier
          </button>
          {appointment.status === "proposed" && (
            <>
              <button className="btn" type="button" disabled={working} onClick={() => void confirm(appointment)}>
                Confirmer
              </button>
              <button className="btn btn-light" type="button" disabled={working}
                      onClick={() => setCancelling({ appointment, reason: "", error: false })}>
                Refuser
              </button>
            </>
          )}
          {appointment.status === "confirmed" && !started && (
            <button className="btn btn-danger-quiet" type="button" disabled={working}
                    onClick={() => setCancelling({ appointment, reason: "", error: false })}>
              Annuler l&apos;entretien
            </button>
          )}
          {appointment.status === "confirmed" && started && (
            <>
              <button className="btn" type="button" disabled={working}
                      onClick={() => setOutcomeForm({ appointment, status: "completed", assessment: null, comment: "", error: false })}>
                Entretien passé
              </button>
              <button className="btn btn-light" type="button" disabled={working}
                      onClick={() => setOutcomeForm({ appointment, status: "no_show", assessment: null, comment: "", error: false })}>
                Candidat absent
              </button>
            </>
          )}
        </div>
      </li>
    );
  }

  return (
    <section className="interviewer-appointments">
      <BackLink />
      <header className="page-intro">
        <h1>Entretiens</h1>
        <p>
          {nextInterview
            ? <>Prochain entretien : <strong>{formatSlot(nextInterview.starts_at, nextInterview.ends_at)}</strong> avec {nextInterview.candidate_name}</>
            : "Aucun entretien confirmé à venir"}
          {pendingCount > 0 ? ` · ${pendingCount} demande${pendingCount > 1 ? "s" : ""} à confirmer` : ""}
          {` · ${freeCount} créneau${freeCount > 1 ? "x" : ""} libre${freeCount > 1 ? "s" : ""}`}
        </p>
      </header>

      {error && <ErrorBanner error={error} onRetry={() => void reload(true)} />}
      {message && (
        <div className="candidate-preregistration-message undo-message" role="status">
          <span>{message}</span>
          {undoable && (
            <button className="btn btn-light btn-sm" type="button" disabled={working} onClick={() => void undoOutcome()}>
              Annuler
            </button>
          )}
        </div>
      )}
      {localError && <p className="candidate-preregistration-error" role="alert">{localError}</p>}

      {loading ? (
        <p className="muted small loading-status" role="status">Chargement de vos disponibilités…</p>
      ) : (
        <>
          {pending.length > 0 && (
            <section className="card interviewer-appointments-list">
              <h2>À confirmer ({pending.length})</h2>
              <ul>{pending.map(renderAppointment)}</ul>
            </section>
          )}

          <section className="card interviewer-appointments-list">
            <h2>Agenda</h2>
            {agenda.length === 0 ? (
              <p className="muted small">Aucun entretien confirmé à venir.</p>
            ) : (
              <ul>{agenda.map(renderAppointment)}</ul>
            )}
            {history.length > 0 && (
              <details className="interviewer-history">
                <summary>Entretiens passés ou annulés ({history.length})</summary>
                <ul>{history.map(renderAppointment)}</ul>
              </details>
            )}
          </section>

          <section className="card interviewer-appointments-list">
            <h2>Créneaux libres</h2>
            {freeSlots.length === 0 ? (
              <p className="muted small">Aucun créneau libre : ajoutez des disponibilités pour que les candidats puissent réserver.</p>
            ) : (
              <ul>
                {freeSlots.map((slot) => (
                  <li key={slot.id}>
                    <span>
                      <strong>{formatSlot(slot.starts_at, slot.ends_at)}</strong>
                      {slot.location_or_link ? ` · ${slot.location_or_link}` : ""}
                    </span>
                    <span className="candidate-appointment-actions">
                      <button className="btn btn-light btn-sm" type="button" disabled={working}
                              onClick={() => setEditing({ slot, ...slotFields(slot) })}>
                        Modifier
                      </button>
                      <button className="btn btn-light btn-sm" type="button" disabled={working} onClick={() => setDeleting(slot)}>
                        Supprimer
                      </button>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}

      <details className="card interviewer-slot-form-card" open={!loading && freeSlots.length === 0 ? true : undefined}>
        <summary><h2>Ajouter une disponibilité</h2></summary>
        <p className="muted small">
          Heure locale (Tunisie). Indiquez une heure de fin pour découper toute la plage en créneaux, et répétez-la
          pour ouvrir les semaines suivantes en une fois.
        </p>
        <form className="interviewer-slot-form" onSubmit={(event) => void createSlot(event)}>
          <label className="field">
            Date *
            <input type="date" lang="fr" required value={day} disabled={working} aria-describedby="slot-day-preview"
                   onChange={(event) => setDay(event.target.value)} />
            <span id="slot-day-preview" className="hint">{day ? longDay(day) : "Choisissez le jour dans le calendrier."}</span>
          </label>
          <label className="field">
            Heure de début *
            <input type="time" required step={900} value={time} disabled={working} onChange={(event) => setTime(event.target.value)} />
          </label>
          <label className="field">
            Jusqu&apos;à (facultatif)
            <input type="time" step={900} value={until} disabled={working} aria-describedby="slot-until-hint"
                   onChange={(event) => setUntil(event.target.value)} />
            <span id="slot-until-hint" className="hint">Laissez vide pour un seul créneau.</span>
          </label>
          <label className="field">
            Durée de chaque créneau
            <select value={duration} disabled={working} onChange={(event) => setDuration(Number(event.target.value))}>
              {DURATIONS.map((minutes) => <option key={minutes} value={minutes}>{minutes} min</option>)}
            </select>
          </label>
          <label className="field">
            Répéter chaque semaine
            <select value={repeat} disabled={working} onChange={(event) => setRepeat(Number(event.target.value))}>
              {REPEATS.map((weeks) => (
                <option key={weeks} value={weeks}>{weeks === 0 ? "Non, une seule fois" : `Oui, ${weeks} semaine${weeks > 1 ? "s" : ""} de plus`}</option>
              ))}
            </select>
          </label>
          <label className="field">
            Salle ou lien de réunion
            <input
              maxLength={2000}
              value={locationOrLink}
              disabled={working}
              onChange={(event) => setLocationOrLink(event.target.value)}
            />
          </label>
          <div className="interviewer-slot-submit">
            <button className="btn" type="submit" disabled={working}>
              {working ? "Enregistrement…" : planned > 1 ? `Ajouter ${planned} créneaux` : "Ajouter le créneau"}
            </button>
          </div>
        </form>
      </details>

      {cancelling && (
        <Modal
          title={cancelling.appointment.status === "proposed" ? "Refuser cette demande ?" : "Annuler cet entretien ?"}
          onClose={() => setCancelling(null)}
          closeOnBackdrop={false}
        >
          <p>
            {cancelling.appointment.candidate_name} · {formatSlot(cancelling.appointment.starts_at, cancelling.appointment.ends_at)}.
            Le créneau sera libéré et le candidat devra en choisir un autre.
          </p>
          <div className="field">
            <label htmlFor="cancel-reason">Motif, visible par le candidat *</label>
            <textarea
              id="cancel-reason"
              rows={3}
              maxLength={500}
              value={cancelling.reason}
              aria-invalid={cancelling.error || undefined}
              aria-describedby="cancel-reason-hint"
              onChange={(event) => setCancelling({ ...cancelling, reason: event.target.value, error: false })}
            />
            <span id="cancel-reason-hint" className={cancelling.error ? "field-error" : "hint"}>
              {cancelling.error ? "Indiquez un motif pour le candidat." : "Par exemple : indisponibilité, créneau à déplacer."}
            </span>
          </div>
          <div className="candidate-appointment-actions modal-actions">
            <button className="btn btn-light" type="button" onClick={() => setCancelling(null)}>Revenir</button>
            <button className="btn btn-danger" type="button" onClick={() => void cancel()}>
              {cancelling.appointment.status === "proposed" ? "Refuser la demande" : "Annuler l'entretien"}
            </button>
          </div>
        </Modal>
      )}

      {outcomeForm && (
        <Modal
          title={outcomeForm.status === "completed" ? "Comment s'est passé l'entretien ?" : "Le candidat ne s'est pas présenté ?"}
          onClose={() => setOutcomeForm(null)}
          closeOnBackdrop={false}
        >
          <p>
            {outcomeForm.appointment.candidate_name} · {formatSlot(outcomeForm.appointment.starts_at, outcomeForm.appointment.ends_at)}.
            {outcomeForm.status === "completed"
              ? " Votre avis est lu par le responsable avant sa décision ; le candidat ne le voit pas."
              : " L'absence est inscrite au dossier du candidat."}
          </p>
          {outcomeForm.status === "completed" && (
            <fieldset className="assessment-choice" aria-describedby="assessment-error">
              <legend>Votre avis *</legend>
              {ASSESSMENTS.map((option) => (
                <label key={option.value} className="assessment-option">
                  <input type="radio" name="assessment" value={option.value}
                         checked={outcomeForm.assessment === option.value}
                         onChange={() => setOutcomeForm({ ...outcomeForm, assessment: option.value, error: false })} />
                  <span><strong>{option.label}</strong><span className="muted small"> · {option.hint}</span></span>
                </label>
              ))}
              {outcomeForm.error && <span id="assessment-error" className="field-error">Choisissez un avis pour clôturer l&apos;entretien.</span>}
            </fieldset>
          )}
          <div className="field">
            <label htmlFor="outcome-comment">
              {outcomeForm.status === "completed" ? "Commentaire pour le responsable (facultatif)" : "Note (facultatif)"}
            </label>
            <textarea id="outcome-comment" rows={3} maxLength={2000} value={outcomeForm.comment}
                      onChange={(event) => setOutcomeForm({ ...outcomeForm, comment: event.target.value })} />
          </div>
          <p className="muted small">Vous pourrez annuler pendant {UNDO_MS / 60_000} minutes en cas d&apos;erreur.</p>
          <div className="candidate-appointment-actions modal-actions">
            <button className="btn btn-light" type="button" onClick={() => setOutcomeForm(null)}>Revenir</button>
            <button className="btn" type="button" onClick={() => void saveOutcome()}>
              {outcomeForm.status === "completed" ? "Clôturer l'entretien" : "Confirmer l'absence"}
            </button>
          </div>
        </Modal>
      )}

      {editing && (
        <Modal title="Modifier le créneau" onClose={() => setEditing(null)} closeOnBackdrop={false}>
          <form className="interviewer-slot-form" onSubmit={(event) => void saveSlot(event)}>
            <label className="field">
              Date *
              <input type="date" required value={editing.day} onChange={(event) => setEditing({ ...editing, day: event.target.value })} />
            </label>
            <label className="field">
              Heure de début *
              <input type="time" required step={900} value={editing.time} onChange={(event) => setEditing({ ...editing, time: event.target.value })} />
            </label>
            <label className="field">
              Durée
              <select value={editing.duration} onChange={(event) => setEditing({ ...editing, duration: Number(event.target.value) })}>
                {[...new Set([...DURATIONS, editing.duration])].sort((a, b) => a - b).map((minutes) => (
                  <option key={minutes} value={minutes}>{minutes} min</option>
                ))}
              </select>
            </label>
            <label className="field">
              Salle ou lien de réunion
              <input maxLength={2000} value={editing.location} onChange={(event) => setEditing({ ...editing, location: event.target.value })} />
            </label>
            <div className="candidate-appointment-actions modal-actions">
              <button className="btn btn-light" type="button" onClick={() => setEditing(null)}>Revenir</button>
              <button className="btn" type="submit">Enregistrer</button>
            </div>
          </form>
        </Modal>
      )}

      {deleting && (
        <Modal title="Supprimer ce créneau ?" onClose={() => setDeleting(null)}>
          <p>{formatSlot(deleting.starts_at, deleting.ends_at)}. Il ne sera plus proposé aux candidats.</p>
          <div className="candidate-appointment-actions modal-actions">
            <button className="btn btn-light" type="button" onClick={() => setDeleting(null)}>Revenir</button>
            <button className="btn btn-danger" type="button" onClick={() => void deleteSlot(deleting)}>Supprimer le créneau</button>
          </div>
        </Modal>
      )}

      {dossier && (
        <Modal title={`Dossier de ${dossier.appointment.candidate_name}`} onClose={() => setDossier(null)} wide>
          {!dossier.data ? (
            <p className="muted loading-status" role="status">Chargement du dossier…</p>
          ) : (
            <div className="dossier-view">
              <dl className="prereg-review">
                <div><dt>Formation</dt><dd>{dossier.data.program_name}{dossier.data.specialty_name ? ` · ${dossier.data.specialty_name}` : ""}</dd></div>
                <div><dt>Rentrée</dt><dd>{dossier.data.academic_year}</dd></div>
                <div><dt>Niveau actuel</dt><dd>{dossier.data.school_level}</dd></div>
                <div><dt>Moyenne déclarée</dt><dd>{dossier.data.declared_average != null ? `${formatGrade(dossier.data.declared_average)} / 20` : "Non renseignée"}</dd></div>
                <div><dt>Téléphone</dt><dd><a href={`tel:${dossier.data.phone.replace(/\s/g, "")}`}>{formatPhone(dossier.data.phone)}</a></dd></div>
                <div><dt>Email</dt><dd><a href={`mailto:${dossier.data.candidate_email}`}>{dossier.data.candidate_email}</a></dd></div>
                <div><dt>Préinscription</dt><dd>{PREREGISTRATION_STATUS[dossier.data.preregistration_status] ?? dossier.data.preregistration_status} · envoyée le {formatDay(dossier.data.submitted_at)}</dd></div>
              </dl>
              <h3>Documents déposés</h3>
              {dossier.data.documents.length === 0 ? <p className="muted small">Aucun document déposé.</p> : (
                <ul className="dossier-view-list">
                  {dossier.data.documents.map((document) => (
                    <li key={document.id}>
                      <strong>{DOC_TYPES[document.doc_type] ?? document.doc_type}</strong> · {document.original_filename}
                      <span className="muted small"> · {formatDay(document.created_at)}</span>
                    </li>
                  ))}
                </ul>
              )}
              <h3>Pré-analyses des matières</h3>
              {dossier.data.equivalence_reports.length === 0 ? <p className="muted small">Aucune pré-analyse.</p> : (
                <ul className="dossier-view-list">
                  {dossier.data.equivalence_reports.map((report) => (
                    <li key={report.id}>
                      <strong>{report.program_name}</strong>
                      {report.indicator_percent != null ? ` · ${Math.round(report.indicator_percent)} %` : ""}
                      {" · "}{REPORT_STATUS[report.status] ?? report.status}
                      <span className="muted small"> · {formatDay(report.created_at)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </Modal>
      )}
    </section>
  );
}
