"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import ErrorBanner from "@/components/ErrorBanner";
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
    <section className="candidate-appointments">
      <header className="page-intro">
        <h2>Mon rendez-vous</h2>
        <p>Consultez les disponibilités, réservez un créneau et confirmez votre entretien.</p>
      </header>

      {error && <ErrorBanner error={error} onRetry={() => void reload(true)} />}
      {message && <p className="candidate-preregistration-message" role="status">{message}</p>}

      {loading ? (
        <p className="muted small" role="status">Chargement des créneaux et rendez-vous…</p>
      ) : (
        <>
          <section className="card candidate-appointments-booking">
            <h3>Créneaux disponibles</h3>
            {bookableApplications.length === 0 ? (
              <p className="muted small">
                Soumettez une préinscription admissible avant de réserver un rendez-vous.
                {" "}<Link href="#candidate-preregistration">Accéder à ma préinscription</Link>
              </p>
            ) : slots.length === 0 ? (
              <p className="muted small">Aucun créneau disponible pour le moment.</p>
            ) : (
              <div className="candidate-appointments-form">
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
                <label className="field">
                  Créneau
                  <select
                    value={slotId}
                    disabled={working}
                    onChange={(event) => setSlotId(event.target.value)}
                  >
                    {slots.map((slot) => (
                      <option key={slot.id} value={slot.id}>
                        {formatDate(slot.starts_at)} · {slot.interviewer_name}
                        {slot.location_or_link ? ` · ${slot.location_or_link}` : ""}
                      </option>
                    ))}
                  </select>
                </label>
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
              <button
                className="btn btn-light btn-sm"
                type="button"
                disabled={working}
                onClick={() => void reload(true)}
              >
                Actualiser
              </button>
            </div>
            {appointments.length === 0 ? (
              <p className="muted small">Aucun rendez-vous réservé.</p>
            ) : (
              <ul>
                {appointments.map((appointment) => (
                  <li key={appointment.id}>
                    <div>
                      <strong>{appointment.program_name}</strong>
                      <p className="muted small">
                        {formatDate(appointment.starts_at)} · {appointment.interviewer_name}
                        {appointment.location_or_link ? ` · ${appointment.location_or_link}` : ""}
                      </p>
                      <span className={`appointment-status appointment-status-${appointment.status}`}>
                        {statusLabel(appointment.status)}
                      </span>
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
