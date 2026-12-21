// Fonctions d'accès aux APIs, groupées par domaine (mêmes noms que le backend, SA-5).
import { CHAT_TIMEOUT_MS, request, requestFile, type Query } from "./client";
import type {
  AdmissionRequirement, AdmissionRequirementInput, AuthLoginResponse, AuthUser, CandidateDocument,
  CandidateDocumentPage, CandidateDocumentType, Appointment, AppointmentInput, AppointmentPage,
  AppointmentUpdateInput, ChatRequest, ChatResponse, ChatHistoryResponse, ChatSessionsResponse,
  Curriculum, CurriculumDetail, CurriculumInput, CurriculumSubjectInput,
  EquivalenceComparison, EquivalenceComparisonRequest, EquivalenceReport, EquivalenceReportPage, EquivalenceReportStatus,
  HealthResponse, Institution, InstitutionPublic, Page,
  OfficialDocument, OfficialDocumentCreateInput, OfficialDocumentIndexingJob, OfficialDocumentPage,
  OfficialDocumentStatus, OfficialDocumentType, OfficialDocumentUpdateInput, OfficialDocumentVersion,
  AppointmentDossier, InterviewSlot, InterviewSlotInput, InterviewSlotUpdateInput, PaymentPlan, PaymentPlanInput, Preregistration, PreregistrationDraft, PreregistrationDraftInput,
  PreregistrationDraftPage, PreregistrationPage, PreregistrationDecisionStatus, PreregistrationReview,
  PreregistrationReviewItem, Program, ProgramCurriculum, ProgramDetail, ProgramInput,
  PublicationStatus, Specialty, SpecialtyInput, Subject, SubjectInput, TuitionFee, TuitionFeeInput,
  AgentConfig, AgentSettingsUpdate, AgentSource,
} from "@/types/api";

export const healthApi = {
  check: () => request<HealthResponse>("/health"),
};

// ---------------------------------------------------------------------------
// Catalogue public (candidats, visiteurs) : informations officielles uniquement
// ---------------------------------------------------------------------------
export interface ProgramQuery extends Query {
  q?: string; school?: string; level?: string; cycle?: string; language?: string; sort?: string;
  page?: number; size?: number;
}

export const programsApi = {
  list: (params?: ProgramQuery) => request<Page<Program>>("/programs", { query: params }),
  get: (id: string) => request<ProgramDetail>(`/programs/${id}`),
  institutions: () => request<InstitutionPublic[]>("/programs/institutions"),
  curriculum: (id: string, academic_year?: string) =>
    request<ProgramCurriculum>(`/programs/${id}/curriculum`, { query: { academic_year } }),
};

// ---------------------------------------------------------------------------
// Gestion du catalogue (responsables, administrateur)
// ---------------------------------------------------------------------------
function crud<T, Input>(base: string) {
  return {
    list: (query?: Query) => request<Page<T>>(base, { query }),
    get: (id: string) => request<T>(`${base}/${id}`),
    create: (body: Input) => request<T>(base, { method: "POST", body }),
    update: (id: string, body: Partial<Input>) => request<T>(`${base}/${id}`, { method: "PATCH", body }),
    remove: (id: string) => request<void>(`${base}/${id}`, { method: "DELETE" }),
  };
}

function publishable<T, Input>(base: string) {
  return {
    ...crud<T, Input>(base),
    setStatus: (id: string, status: PublicationStatus) =>
      request<T>(`${base}/${id}/status`, { method: "POST", body: { status } }),
  };
}

export const catalogApi = {
  institutions: () => request<Institution[]>("/catalog/institutions"),
  programs: {
    ...crud<Program, ProgramInput>("/catalog/programs"),
    specialties: (programId: string) => request<Page<Specialty>>(`/catalog/programs/${programId}/specialties`),
    addSpecialty: (programId: string, body: SpecialtyInput) =>
      request<Specialty>(`/catalog/programs/${programId}/specialties`, { method: "POST", body }),
  },
  specialties: crud<Specialty, SpecialtyInput>("/catalog/specialties"),
  subjects: crud<Subject, SubjectInput>("/catalog/subjects"),
  curricula: {
    ...crud<Curriculum, CurriculumInput>("/catalog/curricula"),
    detail: (id: string) => request<CurriculumDetail>(`/catalog/curricula/${id}`),
    duplicate: (id: string, body: { academic_year: string; version?: number | null; is_active: boolean }) =>
      request<CurriculumDetail>(`/catalog/curricula/${id}/duplicate`, { method: "POST", body }),
    addSubject: (id: string, body: CurriculumSubjectInput) =>
      request<CurriculumDetail>(`/catalog/curricula/${id}/subjects`, { method: "POST", body }),
    updateSubject: (id: string, itemId: string, body: Partial<CurriculumSubjectInput>) =>
      request<CurriculumDetail>(`/catalog/curricula/${id}/subjects/${itemId}`, { method: "PATCH", body }),
    removeSubject: (id: string, itemId: string) =>
      request<CurriculumDetail>(`/catalog/curricula/${id}/subjects/${itemId}`, { method: "DELETE" }),
  },
  admissionRequirements: publishable<AdmissionRequirement, AdmissionRequirementInput>("/catalog/admission-requirements"),
  tuitionFees: publishable<TuitionFee, TuitionFeeInput>("/catalog/tuition-fees"),
  paymentPlans: publishable<PaymentPlan, PaymentPlanInput>("/catalog/payment-plans"),
};

// ---------------------------------------------------------------------------
export const chatApi = {
  sessions: () => request<ChatSessionsResponse>("/chat/sessions"),
  history: (sessionId: string) =>
    request<ChatHistoryResponse>(`/chat/sessions/${encodeURIComponent(sessionId)}/history`),
  sendMessage: (body: ChatRequest) =>
    request<ChatResponse>("/chat/message", { method: "POST", body, timeoutMs: CHAT_TIMEOUT_MS }),
  sendAudio: (audio: Blob, sessionId?: string) => {
    const form = new FormData();
    form.append("audio", audio, "message.webm");
    if (sessionId) form.append("session_id", sessionId);
    return request<ChatResponse & { transcript: string }>("/chat/audio", {
      method: "POST",
      body: form,
      timeoutMs: CHAT_TIMEOUT_MS,
    });
  },
};

export const candidatesApi = {
  me: () => request<unknown>("/candidates/me"),
  list: (params?: { page?: number; size?: number }) => request<Page<unknown>>("/candidates", { query: params }),
};

export const agentConfigApi = {
  get: () => request<AgentConfig>("/agent/config"),
  updateGlobal: (body: AgentSettingsUpdate) =>
    request<AgentConfig>("/agent/config/global", { method: "PUT", body }),
  updateSchool: (school: string, body: AgentSettingsUpdate) =>
    request<AgentConfig>(`/agent/config/schools/${encodeURIComponent(school)}`, { method: "PUT", body }),
  listSources: (school?: string) =>
    request<AgentSource[]>("/agent/config/sources", { query: school ? { school } : undefined }),
  setDocumentEnabled: (documentId: string, agent_enabled: boolean) =>
    request<AgentSource>(`/agent/config/sources/documents/${encodeURIComponent(documentId)}`, {
      method: "PUT",
      body: { agent_enabled },
    }),
};

export const authApi = {
  guest: () => request<{
    access_token: string;
    token_type: string;
    role: string;
    session_id: string;
    expires_at: string;
  }>("/auth/guest", { method: "POST" }),
  register: (full_name: string, email: string, password: string) =>
    request<AuthUser>("/auth/register", { method: "POST", body: { full_name, email, password } }),
  login: (email: string, password: string) =>
    request<AuthLoginResponse>("/auth/login", { method: "POST", body: { email, password } }),
  logout: (refresh_token: string) =>
    request<void>("/auth/logout", { method: "POST", body: { refresh_token } }),
  me: () => request<AuthUser>("/auth/me"),
  requestPasswordReset: (email: string) =>
    request<void>("/auth/password-reset", { method: "POST", body: { email } }),
  checkPasswordReset: (token: string) =>
    request<void>("/auth/password-reset/check", { method: "POST", body: { token } }),
  confirmPasswordReset: (token: string, password: string) =>
    request<void>("/auth/password-reset/confirm", { method: "POST", body: { token, password } }),
  deleteAccount: (password: string) =>
    request<void>("/auth/me", { method: "DELETE", body: { password } }),
};

export const candidateDocumentsApi = {
  list: (page = 1, size = 100) =>
    request<CandidateDocumentPage>("/candidates/me/documents", { query: { page, size } }),
  upload: (docType: CandidateDocumentType, file: File) => {
    const body = new FormData();
    body.append("doc_type", docType);
    body.append("file", file);
    return request<CandidateDocument>("/candidates/me/documents", { method: "POST", body });
  },
  correct: (id: string, extracted_data: Record<string, unknown>) =>
    request<CandidateDocument>(`/candidates/me/documents/${encodeURIComponent(id)}/extraction`, {
      method: "PATCH",
      body: { extracted_data },
    }),
  download: (id: string) =>
    requestFile(`/candidates/me/documents/${encodeURIComponent(id)}/download`),
  remove: (id: string) =>
    request<void>(`/candidates/me/documents/${encodeURIComponent(id)}`, { method: "DELETE" }),
};

export interface OfficialDocumentQuery extends Query {
  program_id?: string;
  doc_type?: OfficialDocumentType;
  status?: OfficialDocumentStatus;
  q?: string;
  page?: number;
  size?: number;
}

export const documentsApi = {
  list: (params?: OfficialDocumentQuery) =>
    request<OfficialDocumentPage>("/documents", { query: params }),
  get: (id: string) =>
    request<OfficialDocument>(`/documents/${encodeURIComponent(id)}`),
  create: ({ title, doc_type, program_id, file, description, language }: OfficialDocumentCreateInput) => {
    const body = new FormData();
    body.append("title", title);
    body.append("doc_type", doc_type);
    body.append("program_id", program_id);
    body.append("file", file);
    if (description) body.append("description", description);
    if (language) body.append("language", language);
    return request<OfficialDocument>("/documents", { method: "POST", body });
  },
  update: (id: string, body: OfficialDocumentUpdateInput) =>
    request<OfficialDocument>(`/documents/${encodeURIComponent(id)}`, { method: "PATCH", body }),
  versions: (id: string) =>
    request<OfficialDocumentVersion[]>(`/documents/${encodeURIComponent(id)}/versions`),
  addVersion: (id: string, file: File, language?: string | null) => {
    const body = new FormData();
    body.append("file", file);
    if (language) body.append("language", language);
    return request<OfficialDocumentVersion>(`/documents/${encodeURIComponent(id)}/versions`, {
      method: "POST",
      body,
    });
  },
  publish: (id: string, versionId: string) =>
    request<OfficialDocument>(`/documents/${encodeURIComponent(id)}/versions/${encodeURIComponent(versionId)}/publish`, {
      method: "POST",
    }),
  download: (id: string, versionId?: string) =>
    requestFile(versionId
      ? `/documents/${encodeURIComponent(id)}/versions/${encodeURIComponent(versionId)}/download`
      : `/documents/${encodeURIComponent(id)}/download`),
  remove: (id: string) =>
    request<void>(`/documents/${encodeURIComponent(id)}`, { method: "DELETE" }),
  indexingJobs: (id: string) =>
    request<OfficialDocumentIndexingJob[]>(`/documents/${encodeURIComponent(id)}/indexing-jobs`),
  reindex: (id: string) =>
    request<OfficialDocumentIndexingJob>(`/documents/${encodeURIComponent(id)}/reindex`, { method: "POST" }),
};

export const candidateEquivalenceApi = {
  preview: (body: EquivalenceComparisonRequest) =>
    request<EquivalenceComparison>("/candidates/me/equivalence-comparisons/preview", { method: "POST", body }),
  compare: (body: EquivalenceComparisonRequest) =>
    request<EquivalenceReport>("/candidates/me/equivalence-comparisons", { method: "POST", body }),
  listMine: (page = 1, size = 20) =>
    request<EquivalenceReportPage>("/candidates/me/equivalence-comparisons", { query: { page, size } }),
  getMine: (id: string) =>
    request<EquivalenceReport>(`/candidates/me/equivalence-comparisons/${encodeURIComponent(id)}`),
  listForReview: (status?: EquivalenceReportStatus, page = 1, size = 100) =>
    request<EquivalenceReportPage>("/equivalence-reports", { query: { status, page, size } }),
  decide: (id: string, status: "validated" | "refused", decision_comment: string) =>
    request<EquivalenceReport>(`/equivalence-reports/${encodeURIComponent(id)}/decision`, {
      method: "PATCH",
      body: { status, decision_comment: decision_comment.trim() || null },
    }),
  reopen: (id: string) =>
    request<EquivalenceReport>(`/equivalence-reports/${encodeURIComponent(id)}/reopen`, { method: "POST" }),
};

export const candidatePreregistrationApi = {
  createDraft: (body: PreregistrationDraftInput) =>
    request<PreregistrationDraft>("/preregistrations", { method: "POST", body }),
  listDrafts: (page = 1, size = 100) =>
    request<PreregistrationDraftPage>("/preregistrations/me/drafts", { query: { page, size } }),
  getDraft: (id: string) =>
    request<PreregistrationDraft>(`/preregistrations/drafts/${encodeURIComponent(id)}`),
  updateDraft: (id: string, body: PreregistrationDraftInput) =>
    request<PreregistrationDraft>(`/preregistrations/drafts/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body,
    }),
  submitDraft: (id: string) =>
    request<Preregistration>(`/preregistrations/drafts/${encodeURIComponent(id)}/submit`, {
      method: "POST",
      body: { data_processing_consent: true },
    }),
  listMine: (page = 1, size = 100) =>
    request<PreregistrationPage>("/preregistrations/me", { query: { page, size } }),
  withdraw: (id: string) =>
    request<Preregistration>(`/preregistrations/${encodeURIComponent(id)}/withdraw`, { method: "POST" }),
};

export const preregistrationReviewApi = {
  list: (params?: { status?: string; q?: string; page?: number; size?: number; sort?: "oldest" | "newest" | "program" }) =>
    request<Page<PreregistrationReviewItem>>("/preregistration-reviews", { query: params }),
  get: (id: string) => request<PreregistrationReview>(`/preregistration-reviews/${encodeURIComponent(id)}`),
  decide: (id: string, status: PreregistrationDecisionStatus, comment: string, acknowledgeMissing = false) =>
    request<PreregistrationReview>(`/preregistration-reviews/${encodeURIComponent(id)}/decision`, {
      method: "PATCH",
      body: { status, comment: comment.trim() || null, acknowledge_missing: acknowledgeMissing },
    }),
  undo: (id: string) =>
    request<PreregistrationReview>(`/preregistration-reviews/${encodeURIComponent(id)}/decision/undo`, { method: "POST" }),
  download: (id: string, documentId: string) =>
    requestFile(`/preregistration-reviews/${encodeURIComponent(id)}/documents/${encodeURIComponent(documentId)}/download`),
};

export const appointmentsApi = {
  createSlot: (body: InterviewSlotInput) =>
    request<InterviewSlot>("/appointments/slots", { method: "POST", body }),
  updateSlot: (id: string, body: InterviewSlotUpdateInput) =>
    request<InterviewSlot>(`/appointments/slots/${encodeURIComponent(id)}`, { method: "PATCH", body }),
  deleteSlot: (id: string) =>
    request<void>(`/appointments/slots/${encodeURIComponent(id)}`, { method: "DELETE" }),
  dossier: (id: string) =>
    request<AppointmentDossier>(`/appointments/${encodeURIComponent(id)}/dossier`),
  listSlots: (params?: { start_at?: string; end_at?: string; page?: number; size?: number }) =>
    request<Page<InterviewSlot>>("/appointments/slots", { query: params }),
  listMine: (page = 1, size = 100) =>
    request<AppointmentPage>("/appointments", { query: { page, size } }),
  book: (body: AppointmentInput) =>
    request<Appointment>("/appointments", { method: "POST", body }),
  update: (id: string, body: AppointmentUpdateInput) =>
    request<Appointment>(`/appointments/${encodeURIComponent(id)}`, { method: "PATCH", body }),
  undoOutcome: (id: string) =>
    request<Appointment>(`/appointments/${encodeURIComponent(id)}/undo-outcome`, { method: "POST" }),
};
