import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  listForReview: vi.fn(),
  decide: vi.fn(),
}));

vi.mock("@/lib/api/services", () => ({
  candidateEquivalenceApi: {
    listForReview: mocks.listForReview,
    decide: mocks.decide,
  },
}));

import EquivalenceReportsManager from "../src/components/manager/EquivalenceReportsManager";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("lets a reviewer validate a pending report with a comment", async () => {
  const report = {
    id: "report-1",
    candidate_id: "candidate-1",
    candidate_name: "Ahmed Candidate",
    candidate_email: "ahmed@example.com",
    program_id: "program-1",
    program_name: "Cycle ingénieur",
    curriculum_id: "curriculum-1",
    specialty_name: "Génie logiciel",
    academic_year: "2026-2027",
    curriculum_version: 1,
    indicator_percent: 72,
    matching_threshold_percent: 50,
    candidate_subjects_count: 2,
    official_subjects_count: 3,
    matched_subjects_count: 2,
    missing_subjects_count: 1,
    matched_subjects: [],
    missing_subjects: [{ name: "Réseaux", code: "NET", credits: 5, hours: 30, is_mandatory: true }],
    unmatched_candidate_subjects: [],
    dimensions_used: ["name"],
    warnings: [],
    method: "Résultat indicatif.",
    status: "to_review" as const,
    created_at: "2026-12-06T12:00:00Z",
    decided_at: null,
    decision_comment: null,
    decided_by_name: null,
  };
  mocks.listForReview.mockResolvedValue({ items: [report], total: 1, page: 1, size: 100 });
  mocks.decide.mockResolvedValue({
    ...report,
    status: "validated",
    decided_at: "2026-12-06T13:00:00Z",
    decision_comment: "Dossier vérifié.",
    decided_by_name: "Responsable IIT",
  });

  render(<EquivalenceReportsManager />);
  expect(await screen.findByText("Ahmed Candidate")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Commentaire de décision"), {
    target: { value: "Dossier vérifié." },
  });
  fireEvent.click(screen.getByRole("button", { name: "Retenir" }));
  fireEvent.click(await screen.findByRole("button", { name: "Confirmer : retenir" }));

  await waitFor(() => expect(mocks.decide).toHaveBeenCalledWith(
    "report-1",
    "validated",
    "Dossier vérifié.",
  ));
  expect(await screen.findByText(/Pré-analyse retenue par Responsable IIT/)).toBeTruthy();
});
