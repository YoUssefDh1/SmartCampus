"use client";

import { useCallback, useEffect, useState } from "react";
import ErrorBanner from "@/components/ErrorBanner";
import Modal from "@/components/ui/Modal";
import { notifyDossierChanged, openDossierStep } from "@/lib/candidate/dossierEvents";
import { formatSlot } from "@/lib/dates";
import { ApiError } from "@/lib/api/errors";
import { appointmentsApi, candidatePreregistrationApi } from "@/lib/api/services";
import type { Appointment, InterviewSlot, Preregistration } from "@/types/api";

const BOOKABLE_STATUSES = new Set(["submitted", "qcm_completed", "validated", "interview_scheduled"]);
const ACTIVE_APPOINTMENT_STATUSES = new Set(["proposed", "confirmed"]);

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

const DAY_HEADING = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long" });
const TIME = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" });

/** Créneaux regroupés par jour, dans l'ordre chronologique. */
function byDay(slots: InterviewSlot[]): { day: string; slots: InterviewSlot[] }[] {
  const groups = new Map<string, InterviewSlot[]>();
  [...slots].sort((a, b) => a.starts_at.localeCompare(b.starts_at)).forEach((slot) => {
    const day = DAY_HEADING.format(new Date(slot.starts_at));
    groups.set(day, [...(groups.get(day) ?? []), slot]);
  });
  return [...groups].map(([day, items]) => ({ day, slots: items }));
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

export default function CandidateAppointments() {
  const [preregistrations, setPreregistrations] = useState<Preregistration[]>([]);
  const [slots, setSlots] = useState<InterviewSlot[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [preregistrationId, setPreregistrationId] = useState("");
  const [slotId, setSlotId] = useState("");
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState<Appointment | null>(null);

  const reload = useCallback(async (showLoading = false) => {
    if (showLoading) setLoading(true);
    setError(null);
    try {
      const [applications, availableSlots, ownAppointments] = await Promise.all([
        candidatePreregistrationApi.listMine(),
        appointmentsApi.listSlots(),
        appointmentsApi.listMine(),
      ]);
      setPreregistrations(applications.items);
      setSlots(availableSlots.items);
      setAppointments(ownAppointments.items);
      setPreregistrationId((current) => {
        const alreadyBooked = new Set(
          ownAppointments.items
            .filter((appointment) => ACTIVE_APPOINTMENT_STATUSES.has(appointment.status))
            .map((appointment) => appointment.preregistration_id),
        );
        const selected = applications.items.find((item) => item.id === current);
        if (selected && BOOKABLE_STATUSES.has(selected.status) && !alreadyBooked.has(selected.id)) return current;
        return applications.items.find((item) =>
          BOOKABLE_STATUSES.has(item.status) && !alreadyBooked.has(item.id),
        )?.id ?? "";
      });
      setSlotId((current) => availableSlots.items.some((slot) => slot.id === current)
        ? current
        : availableSlots.items[0]?.id ?? "");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      if (showLoading) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload(true);
    // Retour sur l'onglet : créneaux et confirmations à jour, sans bouton « Actualiser ».
    const refresh = () => { if (document.visibilityState === "visible") void reload(); };
    document.addEventListener("visibilitychange", refresh);
    return () => document.removeEventListener("visibilitychange", refresh);
  }, [reload]);

  const bookedApplications = new Set(
    appointments
      .filter((appointment) => ACTIVE_APPOINTMENT_STATUSES.has(appointment.status))
      .map((appointment) => appointment.preregistration_id),
  );
  const bookableApplications = preregistrations.filter((item) =>
    BOOKABLE_STATUSES.has(item.status) && !bookedApplications.has(item.id),
  );

  async function bookSlot() {
    if (!preregistrationId || !slotId) return;
    setWorking(true);
    setError(null);
    setMessage(null);
    try {
      await appointmentsApi.book({ preregistration_id: preregistrationId, slot_id: slotId });
      setMessage("Créneau réservé. Confirmez le rendez-vous dans la liste ci-dessous.");
      notifyDossierChanged();
      await reload();
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setWorking(false);
    }
  }

  async function updateAppointment(appointment: Appointment, status: "confirmed" | "cancelled") {
    setCancelling(null);
    setWorking(true);
    setError(null);
    setMessage(null);
    try {
      await appointmentsApi.update(appointment.id, { status });
      setMessage(status === "confirmed" ? "Rendez-vous confirmé." : "Rendez-vous annulé.");
      notifyDossierChanged();
      await reload();
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setWorking(false);
    }
  }

  return (
    <section className="candidate-appointments">
      <header className="page-intro">
        <h2>Mon entretien</h2>
        <p>
          Choisissez un créneau : il est retenu pour vous. Confirmez-le ensuite dans « Mes rendez-vous »
          pour que le chargé d&apos;entretiens sache que vous viendrez.
        </p>
      </header>

      {error && <ErrorBanner error={error} onRetry={() => void reload(true)} />}
      {message && <p className="candidate-preregistration-message" role="status">{message}</p>}

      {loading ? (
        <p className="muted small loading-status" role="status">Chargement des créneaux et rendez-vous…</p>
      ) : (
        <>
          <section className="card candidate-appointments-booking">
            <h3>Créneaux disponibles</h3>
            {bookableApplications.length === 0 ? (
              <div className="empty-action">
                <p className="muted small">
                  {appointments.some((item) => ACTIVE_APPOINTMENT_STATUSES.has(item.status))
                    ? "Votre entretien est déjà réservé : retrouvez-le ci-dessous."
                    : "La réservation s'ouvre une fois votre préinscription envoyée."}
                </p>
                {!appointments.some((item) => ACTIVE_APPOINTMENT_STATUSES.has(item.status)) && (
                  <button className="btn btn-light btn-sm" type="button" onClick={() => openDossierStep("preinscription")}>
                    Aller à ma préinscription
                  </button>
                )}
              </div>
            ) : slots.length === 0 ? (
              <p className="muted small">
                Aucun créneau n&apos;est ouvert pour le moment. Les chargés d&apos;entretien en ajoutent
                régulièrement : revenez dans quelques jours.
              </p>
            ) : (
              <div className="candidate-appointments-form slot-picker">
                {bookableApplications.length > 1 ? (
                  <label className="field">
                    Préinscription
                    <select
                      value={preregistrationId}
                      disabled={working}
                      onChange={(event) => setPreregistrationId(event.target.value)}
                    >
                      {bookableApplications.map((application) => (
                        <option key={application.id} value={application.id}>
                          {application.program_name} · {application.academic_year}
                        </option>
                      ))}
                    </select>
                  </label>
                ) : (
                  <p className="muted small">Pour votre demande en <strong>{bookableApplications[0].program_name}</strong>.</p>
                )}
                <fieldset className="slot-days">
                  <legend>Créneau</legend>
                  {byDay(slots).map((group) => (
                    <div key={group.day} className="slot-day">
                      <p className="slot-day-name">{group.day}</p>
                      <div className="slot-options">
                        {group.slots.map((slot) => (
                          <label key={slot.id} className="slot-option">
                            <input type="radio" name="slot" value={slot.id} checked={slotId === slot.id}
                                   disabled={working} onChange={() => setSlotId(slot.id)} />
                            <span className="slot-option-time">
                              {TIME.format(new Date(slot.starts_at))}–{TIME.format(new Date(slot.ends_at))}
                            </span>
                            <span className="slot-option-meta">
                              {slot.interviewer_name}{slot.location_or_link ? ` · ${slot.location_or_link}` : ""}
                            </span>
                          </label>
                        ))}
                      </div>
                    </div>
                  ))}
                </fieldset>
                <button
                  className="btn"
                  type="button"
                  disabled={working || !preregistrationId || !slotId}
                  onClick={() => void bookSlot()}
                >
                  {working ? "Réservation…" : "Réserver ce créneau"}
                </button>
              </div>
            )}
          </section>

          <section className="card candidate-appointments-list">
            <div className="candidate-appointments-heading">
              <h3>Mes rendez-vous</h3>
            </div>
            {appointments.length === 0 ? (
              <p className="muted small">Aucun entretien réservé pour l&apos;instant.</p>
            ) : (
              <ul>
                {appointments.map((appointment) => (
                  <li key={appointment.id}>
                    <div>
                      <strong>{appointment.program_name}</strong>
                      <p className="muted small">
                        {formatSlot(appointment.starts_at, appointment.ends_at)} · {appointment.interviewer_name}
                        {appointment.location_or_link ? ` · ${appointment.location_or_link}` : ""}
                      </p>
                      <span className={`appointment-status appointment-status-${appointment.status}`}>
                        {statusLabel(appointment.status)}
                      </span>
                      {appointment.status === "cancelled" && appointment.cancellation_reason && (
                        <p className="muted small">Motif indiqué par l&apos;établissement : {appointment.cancellation_reason}</p>
                      )}
                    </div>
                    {ACTIVE_APPOINTMENT_STATUSES.has(appointment.status) && (
                      <div className="candidate-appointment-actions">
                        {appointment.status === "proposed" && (
                          <button
                            className="btn"
                            type="button"
                            disabled={working}
                            onClick={() => void updateAppointment(appointment, "confirmed")}
                          >
                            Confirmer
                          </button>
                        )}
                        <button
                          className="btn btn-light btn-sm"
                          type="button"
                          disabled={working}
                          onClick={() => setCancelling(appointment)}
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

      {cancelling && (
        <Modal title="Annuler cet entretien ?" onClose={() => setCancelling(null)}>
          <p>
            Entretien du {formatSlot(cancelling.starts_at, cancelling.ends_at)} avec {cancelling.interviewer_name}.
            Le créneau sera libéré et vous devrez en réserver un nouveau.
          </p>
          <div className="candidate-preregistration-actions">
            <button className="btn btn-light" type="button" onClick={() => setCancelling(null)}>Garder l&apos;entretien</button>
            <button className="btn btn-danger" type="button" onClick={() => void updateAppointment(cancelling, "cancelled")}>
              Annuler l&apos;entretien
            </button>
          </div>
        </Modal>
      )}
    </section>
  );
}
