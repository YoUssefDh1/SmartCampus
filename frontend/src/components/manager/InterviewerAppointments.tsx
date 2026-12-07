"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError } from "@/lib/api/errors";
import { appointmentsApi } from "@/lib/api/services";
import type { Appointment, AppointmentDossier, InterviewSlot } from "@/types/api";
import ErrorBanner from "@/components/ErrorBanner";
import Modal from "@/components/ui/Modal";
import BackLink from "@/components/manager/BackLink";
import { formatDay, formatSlot } from "@/lib/dates";

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

const DURATIONS = [30, 45, 60, 90];
const REPEATS = [0, 1, 2, 3, 4, 6, 8];

/** Le même créneau, répété chaque semaine : date locale + heure + durée, sans calcul d'heure de fin. */
function slotTimes(day: string, time: string, minutes: number, weeks: number) {
  return Array.from({ length: weeks + 1 }, (_, week) => {
    const start = new Date(`${day}T${time}`);
    start.setDate(start.getDate() + week * 7);
    const end = new Date(start.getTime() + minutes * 60_000);
    return { starts_at: start.toISOString(), ends_at: end.toISOString() };
  });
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
type SlotEdit = { slot: InterviewSlot; day: string; time: string; duration: number; location: string };

export default function InterviewerAppointments() {
  const [slots, setSlots] = useState<InterviewSlot[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [day, setDay] = useState("");
  const [time, setTime] = useState("");
  const [duration, setDuration] = useState(60);
  const [repeat, setRepeat] = useState(0);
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
  }, [reload]);

  /** Action sur le serveur, puis message et rechargement ; les erreurs vont dans la bannière. */
  async function run(action: () => Promise<unknown>, success: string) {
    setWorking(true);
    setError(null);
    setMessage(null);
    try {
      await action();
      setMessage(success);
      await reload();
      return true;
    } catch (caught) {
      setError(toApiError(caught));
      return false;
    } finally {
      setWorking(false);
    }
  }

  async function createSlot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocalError(null);
    setMessage(null);
    const times = slotTimes(day, time, duration, repeat);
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

  async function outcome(appointment: Appointment, status: "completed" | "no_show") {
    await run(() => appointmentsApi.update(appointment.id, { status }),
      status === "completed" ? "Entretien marqué comme passé." : "Absence enregistrée.");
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

  const pendingCount = appointments.filter((item) => item.status === "proposed").length;
  const freeCount = slots.filter((slot) => slot.is_available).length;
  const now = Date.now();

  return (
    <section className="interviewer-appointments">
      <BackLink />
      <header className="page-intro">
        <h1>Entretiens</h1>
        <p>
          {pendingCount > 0
            ? `${pendingCount} demande${pendingCount > 1 ? "s" : ""} à confirmer · `
            : ""}
          {freeCount} créneau{freeCount > 1 ? "x" : ""} libre{freeCount > 1 ? "s" : ""} à venir
        </p>
      </header>

      {error && <ErrorBanner error={error} onRetry={() => void reload(true)} />}
      {message && <p className="candidate-preregistration-message" role="status">{message}</p>}
      {localError && <p className="candidate-preregistration-error" role="alert">{localError}</p>}

      <section className="card interviewer-slot-form-card">
        <h2>Ajouter une disponibilité</h2>
        <p className="muted small">Heure locale (Tunisie). Répétez le créneau pour ouvrir les semaines suivantes en une fois.</p>
        <form className="interviewer-slot-form" onSubmit={(event) => void createSlot(event)}>
          <label className="field">
            Date *
            <input type="date" required value={day} disabled={working} onChange={(event) => setDay(event.target.value)} />
          </label>
          <label className="field">
            Heure de début *
            <input type="time" required step={900} value={time} disabled={working} onChange={(event) => setTime(event.target.value)} />
          </label>
          <label className="field">
            Durée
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
          <button className="btn" type="submit" disabled={working}>
            {working ? "Enregistrement…" : repeat > 0 ? `Ajouter ${repeat + 1} créneaux` : "Ajouter le créneau"}
          </button>
        </form>
      </section>

      {loading ? (
        <p className="muted small" role="status">Chargement de vos disponibilités…</p>
      ) : (
        <>
          <section className="card interviewer-appointments-list">
            <div className="candidate-appointments-heading">
              <h2>Mes créneaux futurs</h2>
              <button className="btn btn-light btn-sm" type="button" disabled={working} onClick={() => void reload(true)}>
                Actualiser
              </button>
            </div>
            {slots.length === 0 ? (
              <p className="muted small">Aucun créneau à venir. Ajoutez-en ci-dessus pour que les candidats puissent réserver.</p>
            ) : (
              <ul>
                {slots.map((slot) => (
                  <li key={slot.id}>
                    <span>
                      <strong>{formatSlot(slot.starts_at, slot.ends_at)}</strong>
                      {slot.location_or_link ? ` · ${slot.location_or_link}` : ""}
                    </span>
                    <span className="candidate-appointment-actions">
                      <span className={`appointment-status ${slot.is_available ? "appointment-status-available" : "appointment-status-reserved"}`}>
                        {slot.is_available ? "Disponible" : "Réservé"}
                      </span>
                      {slot.is_available && (
                        <>
                          <button className="btn btn-light btn-sm" type="button" disabled={working}
                                  onClick={() => setEditing({ slot, ...slotFields(slot) })}>
                            Modifier
                          </button>
                          <button className="btn btn-light btn-sm" type="button" disabled={working} onClick={() => setDeleting(slot)}>
                            Supprimer
                          </button>
                        </>
                      )}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card interviewer-appointments-list">
            <h2>Demandes de rendez-vous</h2>
            {appointments.length === 0 ? (
              <p className="muted small">Aucune demande pour l&apos;instant. Les réservations des candidats apparaîtront ici.</p>
            ) : (
              <ul>
                {appointments.map((appointment) => {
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
                          <button className="btn btn-light" type="button" disabled={working}
                                  onClick={() => setCancelling({ appointment, reason: "", error: false })}>
                            Annuler
                          </button>
                        )}
                        {appointment.status === "confirmed" && started && (
                          <>
                            <button className="btn" type="button" disabled={working} onClick={() => void outcome(appointment, "completed")}>
                              Entretien passé
                            </button>
                            <button className="btn btn-light" type="button" disabled={working} onClick={() => void outcome(appointment, "no_show")}>
                              Candidat absent
                            </button>
                          </>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </>
      )}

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
            <p className="muted" role="status">Chargement du dossier…</p>
          ) : (
            <div className="dossier-view">
              <dl className="prereg-review">
                <div><dt>Formation</dt><dd>{dossier.data.program_name}{dossier.data.specialty_name ? ` · ${dossier.data.specialty_name}` : ""}</dd></div>
                <div><dt>Rentrée</dt><dd>{dossier.data.academic_year}</dd></div>
                <div><dt>Niveau actuel</dt><dd>{dossier.data.school_level}</dd></div>
                <div><dt>Moyenne déclarée</dt><dd>{dossier.data.declared_average != null ? `${dossier.data.declared_average} / 20` : "Non renseignée"}</dd></div>
                <div><dt>Téléphone</dt><dd><a href={`tel:${dossier.data.phone}`}>{dossier.data.phone}</a></dd></div>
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
