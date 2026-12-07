import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  list: vi.fn(),
  upload: vi.fn(),
  correct: vi.fn(),
  download: vi.fn(),
}));

// La connexion est faite par la page /login ; ce composant suppose un candidat connecté.
vi.mock("@/lib/api/services", () => ({
  candidateDocumentsApi: {
    list: mocks.list,
    upload: mocks.upload,
    correct: mocks.correct,
    download: mocks.download,
  },
}));

import CandidateDocuments from "../src/components/candidate/CandidateDocuments";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("uploads a transcript and saves corrected grades", async () => {
  const uploaded = {
    id: "document-1",
    doc_type: "transcript" as const,
    original_filename: "releve.pdf",
    mime_type: "application/pdf",
    size_bytes: 1024,
    created_at: "2026-12-05T12:00:00Z",
    extracted_text: "Algorithmique 15 4",
    extracted_data: {
      subjects: [{ name: "Algorithmique", grade: 15, credits: 4 }],
    },
    extraction_status: "extracted" as const,
    extraction_warning: null,
  };
  mocks.list.mockResolvedValue({ items: [], total: 0, page: 1, size: 100 });
  mocks.upload.mockResolvedValue(uploaded);
  mocks.correct.mockImplementation(async (_id: string, extracted_data: Record<string, unknown>) => ({
    ...uploaded,
    extracted_data,
  }));

  render(<CandidateDocuments />);
  await screen.findByText(/Aucun document pour l/);
  expect(screen.queryByLabelText("Mot de passe")).toBeNull();

  const file = new File(["%PDF-1.7"], "releve.pdf", { type: "application/pdf" });
  fireEvent.change(screen.getByLabelText("Fichier du document"), { target: { files: [file] } });
  fireEvent.submit(screen.getByRole("button", { name: "Déposer le document" }).closest("form")!);

  await screen.findByRole("heading", { name: "releve.pdf" });
  // Le texte brut lu dans le fichier n'est jamais affiché au candidat.
  expect(screen.queryByText(/texte extrait/i)).toBeNull();
  expect(screen.queryByText("Algorithmique 15 4")).toBeNull();
  expect(mocks.upload).toHaveBeenCalledWith("transcript", file);

  fireEvent.change(screen.getByRole("spinbutton", { name: "Note de Algorithmique" }), {
    target: { value: "17" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Enregistrer les corrections" }));

  await waitFor(() => expect(mocks.correct).toHaveBeenCalledWith("document-1", {
    subjects: [{ name: "Algorithmique", grade: 17, credits: 4 }],
  }));
  expect(await screen.findByText("Corrections enregistrées.")).toBeTruthy();
});
