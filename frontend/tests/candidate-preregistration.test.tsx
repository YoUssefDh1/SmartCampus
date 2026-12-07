import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  me: vi.fn(),
  listPrograms: vi.fn(),
  getProgram: vi.fn(),
  createDraft: vi.fn(),
  listDrafts: vi.fn(),
  getDraft: vi.fn(),
  updateDraft: vi.fn(),
  submitDraft: vi.fn(),
  listMine: vi.fn(),
}));

vi.mock("@/lib/api/services", () => ({
  authApi: { me: mocks.me },
  programsApi: { list: mocks.listPrograms, get: mocks.getProgram },
  candidatePreregistrationApi: {
    createDraft: mocks.createDraft,
    listDrafts: mocks.listDrafts,
    getDraft: mocks.getDraft,
    updateDraft: mocks.updateDraft,
    submitDraft: mocks.submitDraft,
    listMine: mocks.listMine,
  },
}));

import CandidatePreregistration from "../src/components/candidate/CandidatePreregistration";

const candidate = {
  id: "candidate-1",
  email: "candidate@example.com",
  full_name: "Amira Candidate",
  role: "candidate",
  school_scope: null,
  is_active: true,
  created_at: "2026-12-01T10:00:00Z",
};

const program = {
  id: "program-1",
  name: "Cycle ingénieur informatique",
  school: "IIT",
  cycle: "engineering",
  degree: "Diplôme ingénieur",
};

const draft = {
  id: "draft-1",
  candidate_id: candidate.id,
  candidate_name: candidate.full_name,
  candidate_email: candidate.email,
  program_id: program.id,
  program_code: "ING-INFO",
  program_name: program.name,
  specialty_id: null,
  specialty_name: null,
  academic_year: "2026-2027",
  phone: "+216 20 000 000",
  school_level: "Cycle préparatoire",
  declared_average: "14.50",
  status: "draft" as const,
  preregistration_id: null,
  created_at: "2026-12-06T10:00:00Z",
  updated_at: "2026-12-06T10:00:00Z",
  submitted_at: null,
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function setup(drafts: typeof draft[] = []) {
  mocks.me.mockResolvedValue(candidate);
  mocks.listPrograms.mockResolvedValue({ items: [program], total: 1, page: 1, size: 100 });
  mocks.getProgram.mockResolvedValue({ ...program, specialties: [] });
  mocks.listDrafts.mockResolvedValue({ items: drafts, total: drafts.length, page: 1, size: 100 });
  mocks.listMine.mockResolvedValue({ items: [], total: 0, page: 1, size: 100 });
}

it("autosaves the candidate's form as a draft through the preregistration API", async () => {
  setup();
  mocks.createDraft.mockResolvedValue(draft);
  mocks.updateDraft.mockResolvedValue(draft);

  render(<CandidatePreregistration />);
  expect(await screen.findByText("candidate@example.com")).toBeTruthy();

  fireEvent.change(screen.getByLabelText(/Formation choisie/), { target: { value: program.id } });
  fireEvent.change(screen.getByLabelText(/Année académique/), { target: { value: "2026-2027" } });
  fireEvent.change(screen.getByLabelText(/Téléphone/), { target: { value: "+216 20 000 000" } });
  fireEvent.change(screen.getByLabelText(/Niveau scolaire actuel/), {
    target: { value: "Cycle préparatoire" },
  });
  fireEvent.change(screen.getByLabelText(/Moyenne déclarée/), { target: { value: "14.5" } });

  // Aucun bouton « Enregistrer » : la saisie part toute seule, une fois la frappe terminée.
  await waitFor(() => expect(mocks.createDraft).toHaveBeenCalledWith({
    program_id: program.id,
    specialty_id: null,
    academic_year: "2026-2027",
    phone: "+216 20 000 000",
    school_level: "Cycle préparatoire",
    declared_average: 14.5,
  }), { timeout: 3000 });
  expect(mocks.createDraft).toHaveBeenCalledTimes(1);
  expect(await screen.findByText(/Brouillon enregistré à/)).toBeTruthy();
});

it("requires explicit consent before submitting a saved draft", async () => {
  setup([draft]);
  render(<CandidatePreregistration />);
  // Le dernier brouillon se rouvre tout seul.
  await waitFor(() => expect((screen.getByLabelText(/Formation choisie/) as HTMLSelectElement).value).toBe(program.id));

  fireEvent.click(screen.getByRole("button", { name: "Vérifier et envoyer" }));

  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(screen.getByText("Cochez cette case pour pouvoir envoyer votre demande.")).toBeTruthy();
  expect(document.activeElement?.id).toBe("prereg-consent");
  expect(mocks.updateDraft).not.toHaveBeenCalled();
  expect(mocks.submitDraft).not.toHaveBeenCalled();
});

it("saves the form, records consent, and displays the submitted request", async () => {
  setup([draft]);
  const submitted = {
    id: "preregistration-1",
    candidate_id: candidate.id,
    candidate_name: candidate.full_name,
    candidate_email: candidate.email,
    program_id: program.id,
    program_code: "ING-INFO",
    program_name: program.name,
    specialty_id: null,
    specialty_name: null,
    academic_year: "2026-2027",
    phone: "+216 20 000 000",
    school_level: "Cycle préparatoire",
    declared_average: "14.50",
    status: "submitted",
    consent_id: "consent-1",
    created_at: "2026-12-06T12:00:00Z",
    updated_at: "2026-12-06T12:00:00Z",
  };
  mocks.updateDraft.mockResolvedValue(draft);
  mocks.submitDraft.mockResolvedValue(submitted);

  render(<CandidatePreregistration />);
  // Le dernier brouillon se rouvre tout seul.
  await waitFor(() => expect((screen.getByLabelText(/Formation choisie/) as HTMLSelectElement).value).toBe(program.id));
  fireEvent.click(screen.getByLabelText(/J’accepte le traitement de mes données/));
  fireEvent.click(screen.getByRole("button", { name: "Vérifier et envoyer" }));
  // Récapitulatif avant l'envoi définitif.
  expect(await screen.findByRole("heading", { name: "Vérifiez votre demande" })).toBeTruthy();
  expect(mocks.submitDraft).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Envoyer ma demande" }));

  await waitFor(() => expect(mocks.updateDraft).toHaveBeenCalled());
  await waitFor(() => expect(mocks.submitDraft).toHaveBeenCalledWith(draft.id));
  expect(await screen.findByRole("heading", { name: "Votre demande est envoyée" })).toBeTruthy();
  expect(screen.getByRole("button", { name: "Réserver mon entretien" })).toBeTruthy();
  expect(screen.getAllByText("Cycle ingénieur informatique").length).toBeGreaterThan(0);
  expect(screen.queryByText("Autres demandes commencées")).toBeNull();
});

it("groups programmes by school and shows the chosen programme's official conditions and fees", async () => {
  setup();
  const isb = { id: "program-2", name: "Licence Nationale en Gestion", school: "ISB",
                institution_name: "International School of Business", level: "Licence", cycle: "bachelor" };
  mocks.listPrograms.mockResolvedValue({
    items: [{ ...program, institution_name: "Institut International de Technologie", level: "Ingénierie" }, isb],
    total: 2, page: 1, size: 100,
  });
  mocks.getProgram.mockResolvedValue({
    ...program, institution_name: "Institut International de Technologie", level: "Ingénierie",
    duration_years: 3, teaching_languages: ["fr", "en"],
    specialties: [{ id: "spec-1", name: "Science de Données et Intelligence Artificielle (SDIA)", description: null }],
    admission_requirements: [{ id: "req-1", description: "Diplôme du cycle préparatoire (MP, PC ou PT).",
                               is_mandatory: false }],
    tuition_fees: [{ id: "fee-1", fee_type: "tuition", study_year: 1, amount: 778, currency: "TND",
                     description: "Étudiants tunisiens." }],
    payment_plans: [],
  });

  render(<CandidatePreregistration />);
  await screen.findByText("candidate@example.com");
  const select = screen.getByLabelText(/Formation choisie/);
  expect(select.querySelector('optgroup[label="International School of Business"]')?.textContent)
    .toContain("Licence Nationale en Gestion (Licence)");

  fireEvent.change(select, { target: { value: program.id } });

  expect(await screen.findByText("Diplôme du cycle préparatoire (MP, PC ou PT).")).toBeTruthy();
  expect(screen.getByText("778 TND")).toBeTruthy();
  expect(screen.getByRole("option", { name: "Science de Données et Intelligence Artificielle (SDIA)" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "Voir la fiche complète de la formation" }).getAttribute("href"))
    .toBe(`/programs/${program.id}`);
});

it("preselects the programme chosen on its page and saves it as a draft", async () => {
  window.history.replaceState(null, "", `/candidate?program=${program.id}#preinscription`);
  setup();
  mocks.createDraft.mockResolvedValue(draft);
  render(<CandidatePreregistration />);
  await waitFor(() => expect((screen.getByLabelText(/Formation choisie/) as HTMLSelectElement).value).toBe(program.id));
  // Le choix fait sur la fiche est gardé comme brouillon, sans rien ressaisir.
  await waitFor(() => expect(mocks.createDraft).toHaveBeenCalledWith(expect.objectContaining({ program_id: program.id })),
                { timeout: 3000 });
  window.history.replaceState(null, "", "/");
});

it("rejects an incomplete Tunisian phone number", async () => {
  setup();
  render(<CandidatePreregistration />);
  await screen.findByText("candidate@example.com");
  fireEvent.change(screen.getByLabelText(/Téléphone/), { target: { value: "20 123" } });
  fireEvent.click(screen.getByRole("button", { name: "Vérifier et envoyer" }));
  expect(await screen.findByText(/Un numéro tunisien compte 8 chiffres/)).toBeTruthy();
});
