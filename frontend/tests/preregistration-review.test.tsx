import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  list: vi.fn(),
  get: vi.fn(),
  decide: vi.fn(),
  listMine: vi.fn(),
  withdraw: vi.fn(),
}));

vi.mock("@/lib/api/services", () => ({
  preregistrationReviewApi: { list: mocks.list, get: mocks.get, decide: mocks.decide, download: vi.fn() },
  candidatePreregistrationApi: { listMine: mocks.listMine, withdraw: mocks.withdraw },
}));
vi.mock("@/lib/auth/useSession", () => ({
  useSession: () => ({ user: { role: "iit_manager", full_name: "Rania Manager" } }),
}));

import CandidateDecision from "../src/components/candidate/CandidateDecision";
import PreregistrationReviews from "../src/components/manager/PreregistrationReviews";

const request = {
  id: "prereg-1", candidate_id: "c-1", candidate_name: "Amira Ben Ali", candidate_email: "amira@example.com",
  program_id: "p-1", program_code: "ING", program_name: "Cycle ingénieur informatique",
  specialty_id: null, specialty_name: null, academic_year: "2026-2027", phone: "+216 20 123 456",
  school_level: "Cycle préparatoire", declared_average: "14.50", status: "submitted", consent_id: "k-1",
  decision_comment: null, decided_at: null, created_at: "2026-12-06T10:00:00Z", updated_at: "2026-12-06T10:00:00Z",
  institution_code: "IIT",
};

afterEach(() => {
  cleanup();
  window.history.replaceState(null, "", "/");
  vi.clearAllMocks();
});

it("lets a manager open a file and ask for a complement with a required message", async () => {
  mocks.list.mockResolvedValue({ items: [request], total: 1, page: 1, size: 20 });
  const dossier = { ...request, decided_by_name: null, documents: [], equivalence_reports: [], interviews: [],
                    history: [{ from_status: null, to_status: "submitted", changed_by_name: null, changed_at: request.created_at }] };
  mocks.get.mockResolvedValue(dossier);
  mocks.decide.mockResolvedValue({ ...dossier, status: "complement_required", decision_comment: "Ajoutez le relevé de L2." });

  render(<PreregistrationReviews />);
  fireEvent.click(await screen.findByRole("link", { name: "Ouvrir le dossier" }));
  expect(await screen.findByRole("heading", { name: "Dossier de Amira Ben Ali" })).toBeTruthy();
  // Chaque dossier a son adresse : lien partageable.
  expect(window.location.search).toContain("dossier=prereg-1");

  fireEvent.click(screen.getByRole("button", { name: "Demander un complément" }));
  fireEvent.click(screen.getByRole("button", { name: /Confirmer : demander un complément/ }));
  expect(await screen.findByText("Précisez la pièce ou l'information attendue.")).toBeTruthy();
  expect(mocks.decide).not.toHaveBeenCalled();

  fireEvent.change(screen.getByLabelText(/Message au candidat/), { target: { value: "Ajoutez le relevé de L2." } });
  fireEvent.click(screen.getByRole("button", { name: /Confirmer : demander un complément/ }));
  await waitFor(() => expect(mocks.decide).toHaveBeenCalledWith("prereg-1", "complement_required", "Ajoutez le relevé de L2.", false));
});

it("asks for an explicit acknowledgement before accepting a file with no transcript and no interview", async () => {
  mocks.list.mockResolvedValue({ items: [request], total: 1, page: 1, size: 20 });
  const dossier = { ...request, decided_by_name: null, documents: [], equivalence_reports: [], interviews: [], undo_until: null,
                    history: [{ from_status: null, to_status: "submitted", changed_by_name: null, changed_at: request.created_at }] };
  mocks.get.mockResolvedValue(dossier);
  mocks.decide.mockResolvedValue({ ...dossier, status: "accepted", undo_until: new Date(Date.now() + 600_000).toISOString() });

  render(<PreregistrationReviews />);
  fireEvent.click(await screen.findByRole("link", { name: "Ouvrir le dossier" }));
  expect(await screen.findByText("Aucun relevé")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Accepter" }));
  fireEvent.click(screen.getByRole("button", { name: /Confirmer : accepter/ }));
  expect(mocks.decide).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("checkbox", { name: /J'accepte ce candidat/ }));
  fireEvent.click(screen.getByRole("button", { name: /Confirmer : accepter/ }));
  await waitFor(() => expect(mocks.decide).toHaveBeenCalledWith("prereg-1", "accepted", "", true));
  expect(await screen.findByRole("button", { name: /Annuler la décision/ })).toBeTruthy();
});

it("shows the school's message to the candidate and lets them withdraw before a decision", async () => {
  mocks.listMine.mockResolvedValue({
    items: [{ ...request, status: "complement_required", decision_comment: "Ajoutez le relevé de L2.", decided_at: "2026-12-07T09:00:00Z" }],
    total: 1, page: 1, size: 20,
  });
  mocks.withdraw.mockResolvedValue({ ...request, status: "withdrawn" });

  render(<CandidateDecision />);
  expect(await screen.findByText("Ajoutez le relevé de L2.")).toBeTruthy();
  expect(screen.getByText("Complément demandé")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Retirer ma demande" }));
  fireEvent.click(await screen.findByRole("button", { name: "Retirer la demande" }));
  await waitFor(() => expect(mocks.withdraw).toHaveBeenCalledWith("prereg-1"));
});
