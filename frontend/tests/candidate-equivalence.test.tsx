import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  listPrograms: vi.fn(),
  curriculum: vi.fn(),
  compare: vi.fn(),
  preview: vi.fn(),
  listMine: vi.fn(),
}));

vi.mock("@/lib/api/services", () => ({
  programsApi: { list: mocks.listPrograms, curriculum: mocks.curriculum },
  candidateEquivalenceApi: { compare: mocks.compare, preview: mocks.preview, listMine: mocks.listMine },
  candidatePreregistrationApi: { listMine: vi.fn().mockResolvedValue({ items: [], total: 0, page: 1, size: 20 }) },
  candidateDocumentsApi: { list: vi.fn().mockResolvedValue({ items: [], total: 1, page: 1, size: 1 }) },
}));

import CandidateEquivalenceComparison from "../src/components/candidate/CandidateEquivalenceComparison";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("compares candidate subjects and shows the indicative rate and missing official courses", async () => {
  mocks.listPrograms.mockResolvedValue({
    items: [{
      id: "program-1", name: "Cycle ingénieur", school: "IIT",
    }],
    total: 1,
    page: 1,
    size: 100,
  });
  mocks.curriculum.mockResolvedValue({
    curricula: [{
      id: "curriculum-1",
      specialty_name: "Génie logiciel",
      academic_year: "2026-2027",
      version: 1,
    }],
  });
  mocks.listMine.mockResolvedValue({ items: [], total: 0, page: 1, size: 20 });
  const comparison = {
    program_id: "program-1",
    program_name: "Cycle ingénieur",
    curriculum_id: "curriculum-1",
    specialty_name: "Génie logiciel",
    academic_year: "2026-2027",
    curriculum_version: 1,
    indicator_percent: 50,
    matching_threshold_percent: 50,
    candidate_subjects_count: 1,
    official_subjects_count: 2,
    matched_subjects_count: 1,
    missing_subjects_count: 1,
    matched_subjects: [{
      candidate_subject_name: "Algorithmique",
      official_subject_name: "Algorithmique",
      official_subject_code: "ALGO",
      score_percent: 100,
      dimensions: { name: 100, content: null, competencies: null, credits: 100, hours: null },
      candidate_credits: 5,
      official_credits: 5,
      candidate_hours: null,
      official_hours: null,
    }],
    missing_subjects: [{
      name: "Electronique",
      code: "ELEC",
      credits: 5,
      hours: null,
      is_mandatory: true,
    }],
    unmatched_candidate_subjects: [],
    dimensions_used: ["name", "credits"],
    warnings: [],
    method: "Résultat indicatif.",
    id: "report-1",
    candidate_id: "candidate-1",
    candidate_name: "Ahmed Candidate",
    candidate_email: "ahmed@example.com",
    status: "to_review",
    created_at: "2026-12-06T12:00:00Z",
    decided_at: null,
    decision_comment: null,
    decided_by_name: null,
  };
  mocks.compare.mockResolvedValue(comparison);
  const { id: _id, candidate_id: _c, candidate_name: _n, candidate_email: _e, status: _s, created_at: _t,
          decided_at: _d, decision_comment: _m, decided_by_name: _b, ...preview } = comparison;
  mocks.preview.mockResolvedValue(preview);

  render(<CandidateEquivalenceComparison />);
  const compareButton = await screen.findByRole("button", { name: "Comparer mes matières" });
  await waitFor(() => expect(compareButton.hasAttribute("disabled")).toBe(false));
  fireEvent.click(compareButton);

  // Auto-évaluation : rien n'est transmis tant que le candidat ne joint pas le rapport.
  expect((await screen.findAllByText(/50\s*%/)).length).toBeGreaterThan(0);
  expect(screen.getByText("Electronique")).toBeTruthy();
  expect(mocks.preview).toHaveBeenCalledWith({ program_id: "program-1", curriculum_id: "curriculum-1" });
  expect(mocks.compare).not.toHaveBeenCalled();
  expect(screen.getByText(/Résultat privé/)).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Joindre à mon dossier" }));
  // Envoi irréversible : une confirmation est demandée avant de transmettre le résultat.
  expect(mocks.compare).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Oui, joindre à mon dossier" }));
  await waitFor(() => expect(mocks.compare).toHaveBeenCalledWith({
    program_id: "program-1",
    curriculum_id: "curriculum-1",
  }));
  expect(await screen.findByText(/Joint à votre dossier/)).toBeTruthy();
});
