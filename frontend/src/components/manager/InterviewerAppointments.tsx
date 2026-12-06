"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError } from "@/lib/api/errors";
import { appointmentsApi } from "@/lib/api/services";
import type { Appointment, InterviewSlot } from "@/types/api";
import ErrorBanner from "@/components/ErrorBanner";

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("fr-FR", {
    dateStyle: "full",
    timeStyle: "short",
  }).format(new Date(value));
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

export default function InterviewerAppointments() {
  const [slots, setSlots] = useState<InterviewSlot[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [startsAt, setStartsAt] = useState("");
  const [endsAt, setEndsAt] = useState("");
  const [locationOrLink, setLocationOrLink] = useState("");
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

  async function createSlot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocalError(null);
    setMessage(null);
    if (new Date(endsAt) <= new Date(startsAt)) {
      setLocalError("La fin du créneau doit être postérieure à son début.");
      return;
    }
    setWorking(true);
    setError(null);
    try {
      await appointmentsApi.createSlot({
        starts_at: new Date(startsAt).toISOString(),
        ends_at: new Date(endsAt).toISOString(),
        location_or_link: locationOrLink.trim() || null,
      });
      setStartsAt("");
      setEndsAt("");
      setLocationOrLink("");
      setMessage("Créneau ajouté à vos disponibilités.");
      await reload();
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setWorking(false);
    }
  }

  async function updateAppointment(appointment: Appointment, status: "confirmed" | "cancelled") {
    setWorking(true);
    setError(null);
    setMessage(null);
    try {
      await appointmentsApi.update(appointment.id, { status });
      setMessage(status === "confirmed" ? "Rendez-vous confirmé." : "Rendez-vous annulé.");
      await reload();
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setWorking(false);
    }
  }

  return (
    <section className="interviewer-appointments">
      <header className="page-intro">
        <h1>Gestion des rendez-vous</h1>
        <p>Enregistrez vos disponibilités et traitez les demandes d’entretien.</p>
      </header>

      {error && <ErrorBanner error={error} onRetry={() => void reload(true)} />}
      {message && <p className="candidate-preregistration-message" role="status">{message}</p>}
      {localError && <p className="candidate-preregistration-error" role="alert">{localError}</p>}

      <section className="card interviewer-slot-form-card">
        <h2>Ajouter une disponibilité</h2>
        <p className="muted small">Les heures sont saisies selon le fuseau horaire de votre navigateur.</p>
        <form className="interviewer-slot-form" onSubmit={(event) => void createSlot(event)}>
          <label className="field">
            Début *
            <input
              type="datetime-local"
              required
              value={startsAt}
              disabled={working}
              onChange={(event) => setStartsAt(event.target.value)}
            />
          </label>
          <label className="field">
            Fin *
            <input
              type="datetime-local"
              required
              value={endsAt}
              disabled={working}
              onChange={(event) => setEndsAt(event.target.value)}
            />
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
            {working ? "Enregistrement…" : "Ajouter le créneau"}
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
              <button
                className="btn btn-light btn-sm"
                type="button"
                disabled={working}
                onClick={() => void reload(true)}
              >
                Actualiser
              </button>
            </div>
            {slots.length === 0 ? (
              <p className="muted small">Aucun créneau futur enregistré.</p>
            ) : (
              <ul>
                {slots.map((slot) => (
                  <li key={slot.id}>
                    <span>
                      <strong>{formatDate(slot.starts_at)}</strong>
                      {" – "}{formatDate(slot.ends_at)}
                      {slot.location_or_link ? ` · ${slot.location_or_link}` : ""}
                    </span>
                    <span className={`appointment-status ${slot.is_available ? "appointment-status-available" : "appointment-status-reserved"}`}>
                      {slot.is_available ? "Disponible" : "Réservé"}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card interviewer-appointments-list">
            <h2>Demandes de rendez-vous</h2>
            {appointments.length === 0 ? (
              <p className="muted small">Aucune demande de rendez-vous.</p>
            ) : (
              <ul>
                {appointments.map((appointment) => (
                  <li key={appointment.id}>
                    <div>
                      <strong>{appointment.candidate_name}</strong>
                      {" · "}{appointment.program_name}
                      <p className="muted small">
                        {formatDate(appointment.starts_at)} · {appointment.candidate_email}
                      </p>
                      <span className={`appointment-status appointment-status-${appointment.status}`}>
                        {statusLabel(appointment.status)}
                      </span>
                    </div>
                    {appointment.status === "proposed" && (
                      <div className="candidate-appointment-actions">
                        <button
                          className="btn"
                          type="button"
                          disabled={working}
                          onClick={() => void updateAppointment(appointment, "confirmed")}
                        >
                          Confirmer
                        </button>
                        <button
                          className="btn btn-light btn-sm"
                          type="button"
                          disabled={working}
                          onClick={() => void updateAppointment(appointment, "cancelled")}
                        >
                          Annuler
                        </button>
                      </div>
                    )}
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
