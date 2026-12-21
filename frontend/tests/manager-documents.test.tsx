import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  listDocuments: vi.fn(),
  listPrograms: vi.fn(),
  create: vi.fn(),
  get: vi.fn(),
  update: vi.fn(),
  versions: vi.fn(),
  addVersion: vi.fn(),
  publish: vi.fn(),
  download: vi.fn(),
  remove: vi.fn(),
  indexingJobs: vi.fn(),
  reindex: vi.fn(),
}));

vi.mock("@/lib/api/services", () => ({
  documentsApi: {
    list: mocks.listDocuments,
    create: mocks.create,
    get: mocks.get,
    update: mocks.update,
    versions: mocks.versions,
    addVersion: mocks.addVersion,
    publish: mocks.publish,
    download: mocks.download,
    remove: mocks.remove,
    indexingJobs: mocks.indexingJobs,
    reindex: mocks.reindex,
  },
  catalogApi: {
    programs: { list: mocks.listPrograms },
  },
}));
vi.mock("@/lib/auth/useSession", () => ({
  useSession: () => ({ user: { role: "iit_manager", full_name: "Rania Manager" } }),
}));
vi.mock("@/components/auth/RequireAccount", () => ({
  default: ({ children }: { children: React.ReactNode }) => children,
}));

import DocumentsPage from "../src/app/manager/documents/page";

const document = {
  id: "document-1",
  institution_id: "institution-1",
  school: "IIT",
  program_id: "program-1",
  program_code: "ING-INFO",
  program_name: "Cycle ingénieur informatique",
  title: "Brochure admissions",
  description: "Document officiel",
  doc_type: "brochure" as const,
  status: "draft" as const,
  original_filename: "brochure.pdf",
  current_version_id: "version-1",
  current_version_number: 1,
  current_mime_type: "application/pdf",
  current_size_bytes: 2048,
  current_checksum_sha256: "checksum",
  current_uploaded_at: "2026-12-06T10:00:00Z",
  created_by_id: "user-1",
  created_at: "2026-12-06T10:00:00Z",
  updated_at: "2026-12-06T10:00:00Z",
  deleted_at: null,
  indexing_status: "succeeded" as const,
  indexing_message: null,
  indexing_finished_at: "2026-12-06T10:05:00Z",
  extraction_warning: null,
};

const version = {
  id: "version-1",
  document_id: document.id,
  version_number: 1,
  original_filename: "brochure.pdf",
  mime_type: "application/pdf",
  size_bytes: 2048,
  checksum_sha256: "checksum",
  language: "fr",
  uploaded_by_id: "user-1",
  uploaded_at: "2026-12-06T10:00:00Z",
  is_current: true,
  extraction_warning: null,
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function mockInitialData() {
  mocks.listDocuments.mockResolvedValue({ items: [document], total: 1, page: 1, size: 20 });
  mocks.listPrograms.mockResolvedValue({
    items: [{ id: "program-1", name: "Cycle ingénieur informatique", school: "IIT" }],
    total: 1,
    page: 1,
    size: 100,
  });
  mocks.versions.mockResolvedValue([version]);
  mocks.get.mockResolvedValue(document);
  mocks.indexingJobs.mockResolvedValue([]);
}

it("lists documents and applies filters", async () => {
  mockInitialData();
  render(<DocumentsPage />);

  expect(await screen.findByText("Brochure admissions")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Type de document"), { target: { value: "brochure" } });
  fireEvent.change(screen.getByLabelText("Statut"), { target: { value: "draft" } });

  await waitFor(() => expect(mocks.listDocuments).toHaveBeenCalledWith(expect.objectContaining({
    doc_type: "brochure",
    status: "draft",
    page: 1,
    size: 20,
  })));
});

it("rejects an unsupported upload before calling the API", async () => {
  mockInitialData();
  render(<DocumentsPage />);
  await screen.findByText("Brochure admissions");
  fireEvent.click(screen.getByRole("button", { name: "+ Nouveau document" }));

  fireEvent.change(screen.getByLabelText("Formation *"), { target: { value: "program-1" } });
  fireEvent.change(screen.getByLabelText("Titre *"), { target: { value: "Règlement" } });
  const file = new File(["not allowed"], "guide.exe", { type: "application/octet-stream" });
  fireEvent.change(screen.getByLabelText(/Fichier \*/), { target: { files: [file] } });
  fireEvent.submit(screen.getByRole("button", { name: "Ajouter le document" }).closest("form")!);

  expect(await screen.findByText(/Formats acceptés/)).toBeTruthy();
  expect(mocks.create).not.toHaveBeenCalled();
});

it("publishes a version and exposes indexing failure with reindex action", async () => {
  mockInitialData();
  mocks.versions.mockResolvedValue([
    version,
    { ...version, id: "version-2", version_number: 2, is_current: false, original_filename: "brochure-v2.pdf" },
  ]);
  mocks.publish.mockResolvedValue({ ...document, current_version_id: "version-2", current_version_number: 2 });
  mocks.get.mockResolvedValue({ ...document, indexing_status: "failed", indexing_message: "Document illisible" });
  mocks.indexingJobs.mockResolvedValue([{
    id: "job-1",
    document_id: document.id,
    version_id: "version-1",
    action: "add",
    status: "failed",
    current_step: null,
    attempt_count: 1,
    max_attempts: 3,
    run_after: "2026-12-06T10:00:00Z",
    embedding_model: null,
    passages_count: null,
    last_error: "Document illisible",
    requested_by_id: null,
    created_at: "2026-12-06T10:00:00Z",
    started_at: "2026-12-06T10:01:00Z",
    finished_at: "2026-12-06T10:02:00Z",
  }]);
  mocks.reindex.mockResolvedValue({
    id: "job-2",
    document_id: document.id,
    version_id: null,
    action: "reindex",
    status: "queued",
    current_step: null,
    attempt_count: 0,
    max_attempts: 3,
    run_after: "2026-12-06T10:00:00Z",
    embedding_model: null,
    passages_count: null,
    last_error: null,
    requested_by_id: "user-1",
    created_at: "2026-12-06T10:03:00Z",
    started_at: null,
    finished_at: null,
  });

  render(<DocumentsPage />);
  fireEvent.click(await screen.findByRole("button", { name: "Gérer" }));
  await screen.findByText("Version 2");
  fireEvent.click(screen.getByRole("button", { name: "Publier" }));
  await waitFor(() => expect(mocks.publish).toHaveBeenCalledWith(document.id, "version-2"));

  expect(await screen.findAllByText("Document illisible")).toHaveLength(2);
  fireEvent.click(screen.getByRole("button", { name: "Réindexer" }));
  await waitFor(() => expect(mocks.reindex).toHaveBeenCalledWith(document.id));
});
