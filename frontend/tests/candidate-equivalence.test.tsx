import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  listPrograms: vi.fn(),
  curriculum: vi.fn(),
  compare: vi.fn(),
  listMine: vi.fn(),
}));

vi.mock("@/lib/api/services", () => ({
  programsApi: { list: mocks.listPrograms, curriculum: mocks.curriculum },
  candidateEquivalenceApi: { compare: mocks.compare, listMine: mocks.listMine },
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
  mocks.compare.mockResolvedValue({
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
  });

  render(<CandidateEquivalenceComparison />);
  const compareButton = await screen.findByRole("button", { name: "Comparer mes matières" });
  await waitFor(() => expect(compareButton.hasAttribute("disabled")).toBe(false));
  fireEvent.click(compareButton);

  expect((await screen.findAllByText(/50\s*%/)).length).toBeGreaterThan(0);
  expect(screen.getByText("Electronique")).toBeTruthy();
  await waitFor(() => expect(mocks.compare).toHaveBeenCalledWith({
    program_id: "program-1",
    curriculum_id: "curriculum-1",
  }));
});
