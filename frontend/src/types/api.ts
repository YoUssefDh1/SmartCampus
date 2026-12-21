// Types des réponses du backend (contrat défini en SA-5 ; catalogue : SA-20 / SA-21).
export interface ApiErrorBody {
  error: { code: string; message: string; details: unknown[]; request_id: string | null };
}

export interface Page<T> { items: T[]; total: number; page: number; size: number }

export interface HealthResponse { status: string; app: string; version: string; environment: string }

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  school_scope: string | null;
  is_active: boolean;
  created_at: string;
}
export interface AuthLoginResponse { access_token: string; refresh_token: string; expires_in: number; user: AuthUser }

export type AgentToolKind = "catalog" | "workflow" | "action";
export type AgentSourceKind = "knowledge_base" | "document";

export interface AgentTool {
  name: string;
  description: string;
  kind: AgentToolKind;
  roles: string[];
  school_scoped: boolean;
  enabled: boolean;
  disabled_for_schools: string[];
}

export interface AgentSettings {
  school: string | null;
  disabled_tools: string[];
  knowledge_base_enabled: boolean;
  uploaded_documents_enabled: boolean;
  updated_at: string | null;
  updated_by_id: string | null;
}

export interface AgentConfig {
  tools: AgentTool[];
  global_settings: AgentSettings;
  schools: AgentSettings[];
}

export interface AgentSettingsUpdate {
  disabled_tools: string[];
  knowledge_base_enabled: boolean;
  uploaded_documents_enabled: boolean;
}

export interface AgentSource {
  kind: AgentSourceKind;
  document_id: string | null;
  file: string;
  title: string;
  school: string | null;
  program_code: string | null;
  document_status: string | null;
  agent_enabled: boolean | null;
  passages: number;
  allowed: boolean;
  reason: string | null;
}

export type CandidateDocumentType = "transcript" | "subject_description";
export type CandidateDocumentExtractionStatus = "extracted" | "needs_review" | "failed";
export interface CandidateDocument {
  id: string;
  doc_type: CandidateDocumentType;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  created_at: string;
  extracted_text: string | null;
  extracted_data: Record<string, unknown>;
  extraction_status: CandidateDocumentExtractionStatus;
  extraction_warning: string | null;
}
export type CandidateDocumentPage = Page<CandidateDocument>;

export type OfficialDocumentType =
  | "brochure"
  | "regulation"
  | "curriculum"
  | "admission_conditions"
  | "equivalence_rules"
  | "other";
export type OfficialDocumentStatus = "draft" | "active" | "archived" | "deleted";
export type OfficialDocumentIndexingStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";
export type OfficialDocumentIndexingAction = "add" | "update" | "delete" | "reindex";
export type OfficialDocumentIndexingStep = "extract" | "chunk" | "embed" | "index" | "cleanup";

export interface OfficialDocument {
  id: string;
  institution_id: string;
  school: string;
  program_id: string;
  program_code: string;
  program_name: string;
  title: string;
  description: string | null;
  doc_type: OfficialDocumentType;
  status: OfficialDocumentStatus;
  original_filename: string;
  current_version_id: string | null;
  current_version_number: number | null;
  current_mime_type: string | null;
  current_size_bytes: number | null;
  current_checksum_sha256: string | null;
  current_uploaded_at: string | null;
  created_by_id: string;
  created_at: string;
  updated_at: string;
  deleted_at: string | null;
  indexing_status: OfficialDocumentIndexingStatus | null;
  indexing_message: string | null;
  indexing_finished_at: string | null;
  extraction_warning: string | null;
}
export type OfficialDocumentPage = Page<OfficialDocument>;

export interface OfficialDocumentVersion {
  id: string;
  document_id: string;
  version_number: number;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  checksum_sha256: string;
  language: string | null;
  uploaded_by_id: string;
  uploaded_at: string;
  is_current: boolean;
  extraction_warning: string | null;
}

export interface OfficialDocumentIndexingJob {
  id: string;
  document_id: string;
  version_id: string | null;
  action: OfficialDocumentIndexingAction;
  status: OfficialDocumentIndexingStatus;
  current_step: OfficialDocumentIndexingStep | null;
  attempt_count: number;
  max_attempts: number;
  run_after: string;
  embedding_model: string | null;
  passages_count: number | null;
  last_error: string | null;
  requested_by_id: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface OfficialDocumentCreateInput {
  title: string;
  doc_type: OfficialDocumentType;
  program_id: string;
  file: File;
  description?: string | null;
  language?: string | null;
}

export interface OfficialDocumentUpdateInput {
  title?: string;
  description?: string | null;
  doc_type?: OfficialDocumentType;
  program_id?: string;
}

export interface ChatRequest { session_id?: string; message: string; new_conversation?: boolean }
export interface ChatSource { source_id: string; title: string; origin: string; page?: number | null }
export interface ChatResponse {
  session_id: string; reply: string; language: string; sources: ChatSource[];
  profile_updates: Record<string, unknown>;
  messages_remaining?: number | null;
  tools_used?: string[];
  pending_action?: { id: string; tool: string; summary: string; expires_at: string } | null;
  next_action: "ask_question" | "explain_program" | "compare_programs" | "start_preregistration" | "handover_human";
}
export interface ChatSessionSummary { id: string; status: string }
export interface ChatHistoryMessage {
  id: string; role: "user" | "assistant" | "system"; content: string; sources?: ChatSource[] | null;
}
export interface ChatHistoryResponse { id: string; messages: ChatHistoryMessage[] }
export interface ChatSessionsResponse { items: ChatSessionSummary[]; total: number }

// ---------------------------------------------------------------------------
// Catalogue : vocabulaire identique à schema.sql + migration 002
// ---------------------------------------------------------------------------
export type Cycle = "preparatory" | "engineering" | "bachelor" | "master" | "other";
export type PublicationStatus = "draft" | "published" | "archived";
export type Visibility = "visible" | "scheduled" | "expired" | "draft" | "archived";
export type RequirementCategory = "admission" | "prerequisite";
export type RequirementKind =
  | "bac_series" | "minimum_average" | "prior_diploma" | "entrance_exam" | "document" | "skill" | "other";
export type FeeType = "application" | "registration" | "tuition" | "other";
export type PaymentMethod = "cash" | "bank_transfer" | "check" | "card" | "online";

export interface Institution { id: string; code: string; name: string }
export interface InstitutionPublic extends Institution { programs_count: number }

export interface Program {
  id: string; institution_id: string; school: string; institution_name: string;
  code: string; name: string; description: string | null; cycle: Cycle; level: string;
  duration_years: number | null; degree: string | null; capacity: number | null;
  teaching_languages: string[]; career_outcomes: string | null; is_active: boolean;
  specialties_count: number; created_at: string; updated_at: string;
  tuition_from?: number | null; tuition_currency?: string | null;
}

export interface ProgramInput {
  institution_id?: string | null; code: string; name: string; description: string | null; cycle: Cycle;
  duration_years: number | null; degree: string | null; capacity: number | null;
  teaching_languages: string[]; career_outcomes: string | null; is_active: boolean;
}

/** Rappel de la formation sur les éléments qui en dépendent. */
export interface ProgramRef { program_id: string; program_code: string; program_name: string; school: string }

export interface PublicationInfo {
  status: PublicationStatus; visibility: Visibility; is_currently_valid: boolean;
  valid_from: string | null; valid_until: string | null; published_at: string | null; published_by_id: string | null;
}

export interface Specialty extends ProgramRef {
  id: string; name: string; description: string | null; is_active: boolean; curricula_count: number;
  created_at: string; updated_at: string;
}
export interface SpecialtyInput { name: string; description: string | null; is_active: boolean }
export interface SpecialtyPublic { id: string; name: string; description: string | null }

export interface Subject {
  id: string; code: string; name: string; description: string | null; usage_count: number;
  created_at: string; updated_at: string;
}
export interface SubjectInput { code: string; name: string; description: string | null }

export interface CurriculumSubject {
  id: string; curriculum_id: string; subject_id: string; subject_code: string; subject_name: string;
  study_year: number; semester: number; coefficient: number | null; credits: number | null; is_mandatory: boolean;
}
export interface CurriculumSubjectInput {
  subject_id: string; study_year: number; semester: number; coefficient: number | null; credits: number | null;
  is_mandatory: boolean;
}
export interface Curriculum extends ProgramRef {
  id: string; specialty_id: string | null; specialty_name: string | null; academic_year: string; version: number;
  description: string | null; is_active: boolean; subjects_count: number; total_credits: number;
  created_at: string; updated_at: string;
}
export interface CurriculumDetail extends Curriculum { subjects: CurriculumSubject[] }
export interface CurriculumInput {
  program_id?: string; specialty_id: string | null; academic_year: string; version: number;
  description: string | null; is_active: boolean;
}

export interface AdmissionRequirementPublic {
  id: string; category: RequirementCategory; kind: RequirementKind; description: string;
  min_average: number | null; accepted_bac_series: string[] | null; required_program_id: string | null;
  required_program_name: string | null; academic_year: string | null; is_mandatory: boolean; position: number;
  valid_from: string | null; valid_until: string | null;
}
export interface AdmissionRequirement extends AdmissionRequirementPublic, ProgramRef, PublicationInfo {
  created_at: string; updated_at: string;
}
export interface AdmissionRequirementInput {
  program_id?: string; category: RequirementCategory; kind: RequirementKind; description: string;
  min_average: number | null; accepted_bac_series: string[] | null; required_program_id: string | null;
  academic_year: string | null; is_mandatory: boolean; position: number;
  valid_from: string | null; valid_until: string | null;
}

export interface TuitionFeePublic {
  id: string; academic_year: string; study_year: number | null; fee_type: FeeType; amount: number;
  currency: string; description: string | null; valid_from: string | null; valid_until: string | null;
}
export interface TuitionFee extends TuitionFeePublic, ProgramRef, PublicationInfo { created_at: string; updated_at: string }
export interface TuitionFeeInput {
  program_id?: string; academic_year: string; study_year: number | null; fee_type: FeeType; amount: number;
  currency: string; description: string | null; valid_from: string | null; valid_until: string | null;
}

export interface Installment {
  id?: string; position?: number; label: string; due_date: string | null; due_description: string | null;
  percentage: number | null; amount: number | null;
}
export interface PaymentPlanPublic {
  id: string; academic_year: string; name: string; description: string | null; payment_methods: PaymentMethod[];
  discount_percent: number | null; currency: string; conditions: string | null; position: number;
  valid_from: string | null; valid_until: string | null; installments: Installment[];
}
export interface PaymentPlan extends PaymentPlanPublic, ProgramRef, PublicationInfo { created_at: string; updated_at: string }
export interface PaymentPlanInput {
  program_id?: string; academic_year: string; name: string; description: string | null;
  payment_methods: PaymentMethod[]; discount_percent: number | null; currency: string; conditions: string | null;
  position: number; valid_from: string | null; valid_until: string | null; installments: Installment[];
}

export interface ProgramDetail extends Program {
  specialties: SpecialtyPublic[];
  admission_requirements: AdmissionRequirementPublic[];
  tuition_fees: TuitionFeePublic[];
  payment_plans: PaymentPlanPublic[];
}
export interface PreregistrationDraftInput {
  program_id: string | null;
  specialty_id: string | null;
  academic_year: string | null;
  phone: string | null;
  school_level: string | null;
  declared_average: number | null;
}
export interface PreregistrationDraft {
  id: string;
  candidate_id: string;
  candidate_name: string;
  candidate_email: string;
  program_id: string | null;
  program_code: string | null;
  program_name: string | null;
  specialty_id: string | null;
  specialty_name: string | null;
  academic_year: string | null;
  phone: string | null;
  school_level: string | null;
  declared_average: number | string | null;
  status: "draft" | "submitted";
  preregistration_id: string | null;
  created_at: string;
  updated_at: string;
  submitted_at: string | null;
}
export type PreregistrationDraftPage = Page<PreregistrationDraft>;
export interface Preregistration {
  id: string;
  candidate_id: string;
  candidate_name: string;
  candidate_email: string;
  program_id: string;
  program_code: string;
  program_name: string;
  specialty_id: string | null;
  specialty_name: string | null;
  academic_year: string;
  phone: string;
  school_level: string;
  declared_average: number | string | null;
  status: PreregistrationStatus;
  consent_id: string;
  decision_comment?: string | null;
  decided_at?: string | null;
  created_at: string;
  updated_at: string;
}
export type PreregistrationPage = Page<Preregistration>;
export type PreregistrationStatus =
  | "submitted" | "qcm_completed" | "validated" | "interview_scheduled" | "interviewed"
  | "complement_required" | "accepted" | "rejected" | "enrolled" | "withdrawn" | "abandoned";
export type PreregistrationDecisionStatus = "validated" | "complement_required" | "accepted" | "rejected";
export interface PreregistrationReviewItem extends Preregistration {
  institution_code: string;
}
export interface PreregistrationReview extends PreregistrationReviewItem {
  decided_by_name: string | null;
  history: { from_status: string | null; to_status: string; changed_by_name: string | null; changed_at: string }[];
  documents: { id: string; doc_type: string; original_filename: string; extraction_status: string; created_at: string }[];
  equivalence_reports: EquivalenceReport[];
  interviews: {
    id: string; status: string; starts_at: string; interviewer_name: string | null; cancellation_reason: string | null;
    assessment: InterviewAssessment | null; assessment_comment: string | null;
  }[];
  /** Jusqu'à quand l'auteur de la dernière décision peut l'annuler. */
  undo_until: string | null;
}
export type InterviewAssessment = "favorable" | "reserved" | "unfavorable";
export interface InterviewSlotInput {
  starts_at: string;
  ends_at: string;
  location_or_link: string | null;
}
export interface InterviewSlot {
  id: string;
  interviewer_id: string;
  interviewer_name: string;
  starts_at: string;
  ends_at: string;
  location_or_link: string | null;
  is_available: boolean;
  created_at: string;
}
export interface AppointmentInput { preregistration_id: string; slot_id: string }
export interface AppointmentUpdateInput {
  status?: "confirmed" | "cancelled" | "completed" | "no_show";
  slot_id?: string;
  /** Avis de l'intervieweur à l'issue de l'entretien (jamais montré au candidat). */
  assessment?: InterviewAssessment;
  comment?: string;
  /** Motif d'annulation, montré au candidat. */
  reason?: string;
}
export interface InterviewSlotUpdateInput {
  starts_at?: string; ends_at?: string; location_or_link?: string | null;
}
export interface AppointmentDossier {
  appointment_id: string; candidate_name: string; candidate_email: string;
  program_name: string; specialty_name: string | null; academic_year: string;
  phone: string; school_level: string; declared_average: number | null;
  preregistration_status: string; submitted_at: string;
  documents: { id: string; doc_type: string; original_filename: string; extraction_status: string; created_at: string }[];
  equivalence_reports: { id: string; program_name: string; indicator_percent: number | null; status: string; created_at: string }[];
}
export interface Appointment {
  id: string;
  preregistration_id: string;
  candidate_id: string;
  candidate_name: string;
  candidate_email: string;
  program_id: string;
  program_name: string;
  slot_id: string;
  interviewer_id: string;
  interviewer_name: string;
  starts_at: string;
  ends_at: string;
  location_or_link: string | null;
  status: "proposed" | "confirmed" | "cancelled" | "completed" | "no_show";
  confirmed_at: string | null;
  cancellation_reason?: string | null;
  assessment?: InterviewAssessment | null;
  assessment_comment?: string | null;
  outcome_at?: string | null;
  created_at: string;
  updated_at: string;
}
export type AppointmentPage = Page<Appointment>;
export interface ProgramCurriculum {
  program_id: string; program_name: string; school: string;
  curricula: (Omit<Curriculum, keyof ProgramRef | "is_active" | "subjects_count" | "created_at" | "updated_at"> & {
    subjects: CurriculumSubject[];
  })[];
}

export interface EquivalenceComparisonRequest { program_id: string; curriculum_id: string }
export interface ComparisonDimensions {
  name: number; content: number | null; competencies: number | null; credits: number | null; hours: number | null;
}
export interface MatchedSubject {
  candidate_subject_name: string; official_subject_name: string; official_subject_code: string;
  score_percent: number; dimensions: ComparisonDimensions;
  candidate_credits: number | null; official_credits: number | null;
  candidate_hours: number | null; official_hours: number | null;
}
export interface MissingOfficialSubject {
  name: string; code: string; credits: number | null; hours: number | null; is_mandatory: boolean;
}
export interface EquivalenceComparison {
  program_id: string; program_name: string; curriculum_id: string; specialty_name: string | null;
  academic_year: string; curriculum_version: number; indicator_percent: number;
  matching_threshold_percent: number; candidate_subjects_count: number; official_subjects_count: number;
  matched_subjects_count: number; missing_subjects_count: number;
  matched_subjects: MatchedSubject[]; missing_subjects: MissingOfficialSubject[];
  unmatched_candidate_subjects: string[];
  dimensions_used: Array<"name" | "content" | "competencies" | "credits" | "hours">;
  warnings: string[]; method: string;
}
export type EquivalenceReportStatus = "to_review" | "validated" | "refused";
export interface EquivalenceReport extends EquivalenceComparison {
  id: string; candidate_id: string; candidate_name: string; candidate_email: string;
  status: EquivalenceReportStatus; created_at: string; decided_at: string | null;
  decision_comment: string | null; decided_by_name: string | null;
}
export type EquivalenceReportPage = Page<EquivalenceReport>;
