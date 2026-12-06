import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  login: vi.fn(),
  register: vi.fn(),
  list: vi.fn(),
  upload: vi.fn(),
  correct: vi.fn(),
  download: vi.fn(),
  setToken: vi.fn(),
  clearToken: vi.fn(),
}));

vi.mock("@/lib/api/services", () => ({
  authApi: { login: mocks.login, register: mocks.register },
  candidateDocumentsApi: {
    list: mocks.list,
    upload: mocks.upload,
    correct: mocks.correct,
    download: mocks.download,
  },
}));

vi.mock("@/lib/api/token", () => ({
  tokenRole: () => null,
  tokenStore: {
    get: () => null,
    set: mocks.setToken,
    clear: mocks.clearToken,
  },
}));

import CandidateDocuments from "../src/components/candidate/CandidateDocuments";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("logs in a candidate, uploads a transcript, and saves corrected grades", async () => {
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
  mocks.login.mockResolvedValue({
    access_token: "candidate-token",
    refresh_token: "refresh-token",
    expires_in: 1800,
    user: { role: "candidate" },
  });
  mocks.list.mockResolvedValue({ items: [], total: 0, page: 1, size: 100 });
  mocks.upload.mockResolvedValue(uploaded);
  mocks.correct.mockImplementation(async (_id: string, extracted_data: Record<string, unknown>) => ({
    ...uploaded,
    extracted_data,
  }));

  render(<CandidateDocuments />);
  fireEvent.change(await screen.findByLabelText("Adresse e-mail"), {
    target: { value: "candidate@example.test" },
  });
  fireEvent.change(screen.getByLabelText("Mot de passe"), { target: { value: "SecurePassword123!" } });
  fireEvent.click(screen.getByRole("button", { name: "Se connecter" }));

  await screen.findByLabelText("Fichier du document");
  expect(mocks.setToken).toHaveBeenCalledWith("candidate-token");

  const file = new File(["%PDF-1.7"], "releve.pdf", { type: "application/pdf" });
  fireEvent.change(screen.getByLabelText("Fichier du document"), { target: { files: [file] } });
  fireEvent.submit(screen.getByRole("button", { name: "Déposer le document" }).closest("form")!);

  await screen.findByRole("heading", { name: "releve.pdf" });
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
