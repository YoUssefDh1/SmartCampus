import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  listPreregistrations: vi.fn(),
  listSlots: vi.fn(),
  listAppointments: vi.fn(),
  book: vi.fn(),
  updateAppointment: vi.fn(),
  createSlot: vi.fn(),
  dossier: vi.fn(),
  undoOutcome: vi.fn(),
}));

vi.mock("@/lib/api/services", () => ({
  appointmentsApi: {
    listSlots: mocks.listSlots,
    listMine: mocks.listAppointments,
    book: mocks.book,
    update: mocks.updateAppointment,
    createSlot: mocks.createSlot,
    dossier: mocks.dossier,
    undoOutcome: mocks.undoOutcome,
  },
  candidatePreregistrationApi: { listMine: mocks.listPreregistrations },
}));

import CandidateAppointments from "../src/components/candidate/CandidateAppointments";
import InterviewerAppointments from "../src/components/manager/InterviewerAppointments";

const slot = {
  id: "slot-1",
  interviewer_id: "interviewer-1",
  interviewer_name: "Interviewer One",
  starts_at: "2027-01-15T10:00:00Z",
  ends_at: "2027-01-15T11:00:00Z",
  location_or_link: "Salle 2",
  is_available: true,
  created_at: "2026-12-06T10:00:00Z",
};

const preregistration = {
  id: "application-1",
  candidate_id: "candidate-1",
  candidate_name: "Amira Candidate",
  candidate_email: "amira@example.com",
  program_id: "program-1",
  program_code: "ING-INFO",
  program_name: "Cycle ingénieur informatique",
  specialty_id: null,
  specialty_name: null,
  academic_year: "2026-2027",
  phone: "+216 20 000 000",
  school_level: "Cycle préparatoire",
  declared_average: 14.5,
  status: "submitted",
  consent_id: "consent-1",
  created_at: "2026-12-06T10:00:00Z",
  updated_at: "2026-12-06T10:00:00Z",
};

const appointment = {
  id: "appointment-1",
  preregistration_id: preregistration.id,
  candidate_id: preregistration.candidate_id,
  candidate_name: preregistration.candidate_name,
  candidate_email: preregistration.candidate_email,
  program_id: preregistration.program_id,
  program_name: preregistration.program_name,
  slot_id: slot.id,
  interviewer_id: slot.interviewer_id,
  interviewer_name: slot.interviewer_name,
  starts_at: slot.starts_at,
  ends_at: slot.ends_at,
  location_or_link: slot.location_or_link,
  status: "proposed" as const,
  confirmed_at: null,
  created_at: "2026-12-06T10:00:00Z",
  updated_at: "2026-12-06T10:00:00Z",
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("lets candidates reserve an available slot and confirm the proposed appointment", async () => {
  mocks.listPreregistrations.mockResolvedValue({
    items: [preregistration], total: 1, page: 1, size: 100,
  });
  mocks.listSlots
    .mockResolvedValueOnce({ items: [slot], total: 1, page: 1, size: 50 })
    .mockResolvedValue({ items: [], total: 0, page: 1, size: 50 });
  mocks.listAppointments
    .mockResolvedValueOnce({ items: [], total: 0, page: 1, size: 100 })
    .mockResolvedValueOnce({ items: [appointment], total: 1, page: 1, size: 100 })
    .mockResolvedValueOnce({
      items: [{ ...appointment, status: "confirmed", confirmed_at: "2026-12-06T12:00:00Z" }],
      total: 1,
      page: 1,
      size: 100,
    });
  mocks.book.mockResolvedValue(appointment);
  mocks.updateAppointment.mockResolvedValue({ ...appointment, status: "confirmed" });

  render(<CandidateAppointments />);
  fireEvent.click(await screen.findByRole("button", { name: "Réserver ce créneau" }));

  await waitFor(() => expect(mocks.book).toHaveBeenCalledWith({
    preregistration_id: preregistration.id,
    slot_id: slot.id,
  }));
  fireEvent.click(await screen.findByRole("button", { name: "Confirmer" }));
  await waitFor(() => expect(mocks.updateAppointment).toHaveBeenCalledWith(
    appointment.id,
    { status: "confirmed" },
  ));
  expect(await screen.findByText("Rendez-vous confirmé.")).toBeTruthy();
  expect(screen.getByText("Confirmé")).toBeTruthy();
});

it("lets interviewers create a time slot with a timezone-aware API value", async () => {
  mocks.listSlots.mockResolvedValue({ items: [], total: 0, page: 1, size: 50 });
  mocks.listAppointments.mockResolvedValue({ items: [], total: 0, page: 1, size: 100 });
  mocks.createSlot.mockResolvedValue(slot);

  render(<InterviewerAppointments />);
  const startsAt = "2027-01-15T10:00";
  const endsAt = "2027-01-15T11:00";
  fireEvent.change(screen.getByLabelText(/^Date/), { target: { value: "2027-01-15" } });
  fireEvent.change(screen.getByLabelText(/Heure de début/), { target: { value: "10:00" } });
  fireEvent.change(screen.getByLabelText(/Salle ou lien/), { target: { value: "Salle 2" } });
  fireEvent.click(screen.getByRole("button", { name: "Ajouter le créneau" }));

  await waitFor(() => expect(mocks.createSlot).toHaveBeenCalledWith({
    starts_at: new Date(startsAt).toISOString(),
    ends_at: new Date(endsAt).toISOString(),
    location_or_link: "Salle 2",
  }));
  expect(await screen.findByText("Créneau ajouté à vos disponibilités.")).toBeTruthy();
});

it("lets interviewers confirm a candidate's proposed appointment", async () => {
  mocks.listSlots.mockResolvedValue({ items: [slot], total: 1, page: 1, size: 50 });
  mocks.listAppointments
    .mockResolvedValueOnce({ items: [appointment], total: 1, page: 1, size: 100 })
    .mockResolvedValue({ items: [{ ...appointment, status: "confirmed" }], total: 1, page: 1, size: 100 });
  mocks.updateAppointment.mockResolvedValue({ ...appointment, status: "confirmed" });

  render(<InterviewerAppointments />);
  fireEvent.click(await screen.findByRole("button", { name: "Confirmer" }));

  await waitFor(() => expect(mocks.updateAppointment).toHaveBeenCalledWith(
    appointment.id,
    { status: "confirmed" },
  ));
  expect(await screen.findByText("Rendez-vous confirmé.")).toBeTruthy();
});

it("asks interviewers for a reason before refusing a request and shows the candidate's file", async () => {
  mocks.listSlots.mockResolvedValue({ items: [slot], total: 1, page: 1, size: 50 });
  mocks.listAppointments.mockResolvedValue({ items: [appointment], total: 1, page: 1, size: 100 });
  mocks.updateAppointment.mockResolvedValue({ ...appointment, status: "cancelled" });
  mocks.dossier.mockResolvedValue({
    appointment_id: appointment.id, candidate_name: "Amira Candidate", candidate_email: "amira@example.com",
    program_name: "Cycle ingénieur informatique", specialty_name: null, academic_year: "2026-2027",
    phone: "+216 20 000 000", school_level: "Cycle préparatoire", declared_average: 14.5,
    preregistration_status: "interview_scheduled", submitted_at: "2026-12-06T10:00:00Z",
    documents: [{ id: "doc-1", doc_type: "transcript", original_filename: "releve.pdf",
                  extraction_status: "extracted", created_at: "2026-12-06T10:00:00Z" }],
    equivalence_reports: [],
  });

  render(<InterviewerAppointments />);
  fireEvent.click(await screen.findByRole("button", { name: "Voir le dossier" }));
  expect(await screen.findByText(/releve\.pdf/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Fermer" }));

  fireEvent.click(screen.getByRole("button", { name: "Refuser" }));
  fireEvent.click(await screen.findByRole("button", { name: "Refuser la demande" }));
  expect(await screen.findByText("Indiquez un motif pour le candidat.")).toBeTruthy();
  expect(mocks.updateAppointment).not.toHaveBeenCalled();

  fireEvent.change(screen.getByLabelText(/Motif, visible par le candidat/), { target: { value: "Indisponible." } });
  fireEvent.click(screen.getByRole("button", { name: "Refuser la demande" }));
  await waitFor(() => expect(mocks.updateAppointment).toHaveBeenCalledWith(
    appointment.id, { status: "cancelled", reason: "Indisponible." },
  ));
});

it("asks interviewers for their opinion before closing an interview, then offers to undo", async () => {
  const past = { ...appointment, status: "confirmed" as const, starts_at: "2026-01-10T10:00:00Z", ends_at: "2026-01-10T11:00:00Z" };
  mocks.listSlots.mockResolvedValue({ items: [], total: 0, page: 1, size: 50 });
  mocks.listAppointments.mockResolvedValue({ items: [past], total: 1, page: 1, size: 100 });
  mocks.updateAppointment.mockResolvedValue({ ...past, status: "completed", assessment: "reserved" });
  mocks.undoOutcome.mockResolvedValue(past);

  render(<InterviewerAppointments />);
  fireEvent.click(await screen.findByRole("button", { name: "Entretien passé" }));
  fireEvent.click(await screen.findByRole("button", { name: "Clôturer l'entretien" }));
  expect(await screen.findByText("Choisissez un avis pour clôturer l'entretien.")).toBeTruthy();
  expect(mocks.updateAppointment).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("radio", { name: /Réservé/ }));
  fireEvent.change(screen.getByLabelText(/Commentaire pour le responsable/), { target: { value: "Bases solides, anglais à revoir." } });
  fireEvent.click(screen.getByRole("button", { name: "Clôturer l'entretien" }));
  await waitFor(() => expect(mocks.updateAppointment).toHaveBeenCalledWith(past.id, {
    status: "completed", assessment: "reserved", comment: "Bases solides, anglais à revoir.",
  }));

  fireEvent.click(await screen.findByRole("button", { name: "Annuler" }));
  await waitFor(() => expect(mocks.undoOutcome).toHaveBeenCalledWith(past.id));
});
