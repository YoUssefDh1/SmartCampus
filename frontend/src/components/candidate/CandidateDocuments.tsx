"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { authApi, candidateDocumentsApi } from "@/lib/api/services";
import { ApiError } from "@/lib/api/errors";
import { tokenRole, tokenStore } from "@/lib/api/token";
import type {
  CandidateDocument,
  CandidateDocumentType,
} from "@/types/api";
import ErrorBanner from "@/components/ErrorBanner";

type SubjectDraft = {
  name: string;
  grade: string;
  credits: string;
  coefficient: string;
  semester: string;
};

const EMPTY_SUBJECT: SubjectDraft = {
  name: "",
  grade: "",
  credits: "",
  coefficient: "",
  semester: "",
};

const TRANSCRIPT_METADATA = [
  ["candidate_name", "Nom du candidat"],
  ["institution", "Établissement"],
  ["program", "Formation"],
  ["academic_year", "Année universitaire"],
] as const;

const DESCRIPTION_FIELDS = [
  ["course_name", "Intitulé de la matière", "text"],
  ["objectives", "Objectifs", "textarea"],
  ["content", "Contenu", "textarea"],
  ["hours", "Volume horaire", "number"],
  ["credits", "Crédits", "number"],
  ["description", "Description / texte extrait", "textarea"],
] as const;

function getString(data: Record<string, unknown>, key: string): string {
  const value = data[key];
  return typeof value === "string" || typeof value === "number" ? String(value) : "";
}

function toSubjectDrafts(data: Record<string, unknown>): SubjectDraft[] {
  if (!Array.isArray(data.subjects)) return [];
  return data.subjects.flatMap((item) => {
    if (!item || typeof item !== "object" || Array.isArray(item)) return [];
    const subject = item as Record<string, unknown>;
    return [{
      name: getString(subject, "name"),
      grade: getString(subject, "grade"),
      credits: getString(subject, "credits"),
      coefficient: getString(subject, "coefficient"),
      semester: getString(subject, "semester"),
    }];
  });
}

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

function optionalNumber(value: string): number | undefined {
  if (!value.trim()) return undefined;
  const number = Number(value);
  return Number.isFinite(number) ? number : undefined;
}

function statusLabel(status: CandidateDocument["extraction_status"]): string {
  switch (status) {
    case "extracted": return "Extraction terminée";
    case "needs_review": return "Vérification requise";
    case "failed": return "Extraction impossible";
  }
}

function statusClass(status: CandidateDocument["extraction_status"]): string {
  switch (status) {
    case "extracted": return "candidate-doc-status candidate-doc-status-ok";
    case "needs_review": return "candidate-doc-status candidate-doc-status-review";
    case "failed": return "candidate-doc-status candidate-doc-status-failed";
  }
}

function DocumentEditor({
  document,
  saving,
  onCorrect,
  onDownload,
}: {
  document: CandidateDocument;
  saving: boolean;
  onCorrect: (id: string, data: Record<string, unknown>) => Promise<void>;
  onDownload: (document: CandidateDocument) => Promise<void>;
}) {
  const [subjects, setSubjects] = useState(() => toSubjectDrafts(document.extracted_data));
  const [metadata, setMetadata] = useState(() =>
    Object.fromEntries(TRANSCRIPT_METADATA.map(([key]) => [key, getString(document.extracted_data, key)])),
  );
  const [description, setDescription] = useState(() =>
    Object.fromEntries(DESCRIPTION_FIELDS.map(([key]) => [key, getString(document.extracted_data, key)])),
  );
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    setSubjects(toSubjectDrafts(document.extracted_data));
    setMetadata(Object.fromEntries(
      TRANSCRIPT_METADATA.map(([key]) => [key, getString(document.extracted_data, key)]),
    ));
    setDescription(Object.fromEntries(
      DESCRIPTION_FIELDS.map(([key]) => [key, getString(document.extracted_data, key)]),
    ));
  }, [document.id, document.extracted_data]);

  function updateSubject(index: number, field: keyof SubjectDraft, value: string) {
    setSubjects((current) => current.map((subject, itemIndex) =>
      itemIndex === index ? { ...subject, [field]: value } : subject,
    ));
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocalError(null);
    const data: Record<string, unknown> = { ...document.extracted_data };

    if (document.doc_type === "transcript") {
      const entries = subjects.filter((subject) => subject.name.trim());
      if (entries.length === 0) {
        setLocalError("Ajoutez au moins une matière avant d’enregistrer le relevé.");
        return;
      }
      data.subjects = entries.map((subject) => {
        const row: Record<string, unknown> = { name: subject.name.trim() };
        const grade = optionalNumber(subject.grade);
        const credits = optionalNumber(subject.credits);
        const coefficient = optionalNumber(subject.coefficient);
        if (grade !== undefined) row.grade = grade;
        if (credits !== undefined) row.credits = credits;
        if (coefficient !== undefined) row.coefficient = coefficient;
        if (subject.semester.trim()) row.semester = subject.semester.trim();
        return row;
      });
      for (const [key] of TRANSCRIPT_METADATA) {
        if (metadata[key].trim()) data[key] = metadata[key].trim();
        else delete data[key];
      }
    } else {
      for (const [key, _label, type] of DESCRIPTION_FIELDS) {
        const value = description[key].trim();
        if (!value) {
          delete data[key];
        } else if (type === "number") {
          const number = optionalNumber(value);
          if (number === undefined || number < 0) {
            setLocalError(`${_label} doit être un nombre positif ou nul.`);
            return;
          }
          data[key] = number;
        } else {
          data[key] = value;
        }
      }
    }

    await onCorrect(document.id, data);
  }

  return (
    <article className="card candidate-document-card">
      <div className="candidate-document-heading">
        <div>
          <h3>{document.original_filename}</h3>
          <p className="muted small">
            {document.doc_type === "transcript" ? "Relevé de notes" : "Descriptif de matières"}
            {" · "}{(document.size_bytes / 1024 / 1024).toFixed(2)} Mio
            {" · "}{new Intl.DateTimeFormat("fr-FR").format(new Date(document.created_at))}
          </p>
        </div>
        <span className={statusClass(document.extraction_status)}>
          {statusLabel(document.extraction_status)}
        </span>
      </div>
      {document.extraction_warning && (
        <p className="candidate-doc-warning" role="status">{document.extraction_warning}</p>
      )}

      <form className="candidate-editor" onSubmit={save}>
        {document.doc_type === "transcript" ? (
          <>
            <div className="candidate-metadata-grid">
              {TRANSCRIPT_METADATA.map(([key, label]) => (
                <label className="field" key={key}>
                  {label}
                  <input
                    value={metadata[key]}
                    onChange={(event) => setMetadata((current) => ({
                      ...current,
                      [key]: event.target.value,
                    }))}
                  />
                </label>
              ))}
            </div>
            <div className="candidate-subjects-head">
              <h4>Matières et notes</h4>
              <button
                className="btn btn-light btn-sm"
                type="button"
                onClick={() => setSubjects((current) => [...current, { ...EMPTY_SUBJECT }])}
              >
                Ajouter une matière
              </button>
            </div>
            {subjects.length === 0 ? (
              <p className="muted small">Aucune matière reconnue. Vous pouvez les saisir manuellement.</p>
            ) : (
              <div className="table-wrap">
                <table className="table table-stack candidate-subject-table">
                  <thead>
                    <tr>
                      <th>Matière</th><th>Note / 20</th><th>Crédits</th>
                      <th>Coefficient</th><th>Semestre</th><th><span className="sr-only">Action</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {subjects.map((subject, index) => (
                      <tr key={`${index}-${subject.name}`}>
                        <td data-label="Matière">
                          <label className="sr-only" htmlFor={`${document.id}-subject-${index}`}>
                            Nom de la matière {index + 1}
                          </label>
                          <input
                            id={`${document.id}-subject-${index}`}
                            required
                            value={subject.name}
                            onChange={(event) => updateSubject(index, "name", event.target.value)}
                          />
                        </td>
                        <td data-label="Note / 20">
                          <input
                            aria-label={`Note de ${subject.name || `la matière ${index + 1}`}`}
                            type="number" min="0" max="20" step="0.01"
                            value={subject.grade}
                            onChange={(event) => updateSubject(index, "grade", event.target.value)}
                          />
                        </td>
                        <td data-label="Crédits">
                          <input
                            aria-label={`Crédits de ${subject.name || `la matière ${index + 1}`}`}
                            type="number" min="0" step="0.1"
                            value={subject.credits}
                            onChange={(event) => updateSubject(index, "credits", event.target.value)}
                          />
                        </td>
                        <td data-label="Coefficient">
                          <input
                            aria-label={`Coefficient de ${subject.name || `la matière ${index + 1}`}`}
                            type="number" min="0" step="0.1"
                            value={subject.coefficient}
                            onChange={(event) => updateSubject(index, "coefficient", event.target.value)}
                          />
                        </td>
                        <td data-label="Semestre">
                          <input
                            aria-label={`Semestre de ${subject.name || `la matière ${index + 1}`}`}
                            value={subject.semester}
                            onChange={(event) => updateSubject(index, "semester", event.target.value)}
                          />
                        </td>
                        <td className="actions">
                          <button
                            className="btn btn-ghost danger"
                            type="button"
                            aria-label={`Supprimer ${subject.name || `la matière ${index + 1}`}`}
                            onClick={() => setSubjects((current) =>
                              current.filter((_, itemIndex) => itemIndex !== index),
                            )}
                          >
                            Supprimer
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        ) : (
          <div className="candidate-description-fields">
            {DESCRIPTION_FIELDS.map(([key, label, type]) => (
              <label className="field" key={key}>
                {label}
                {type === "textarea" ? (
                  <textarea
                    rows={key === "description" ? 6 : 3}
                    value={description[key]}
                    onChange={(event) => setDescription((current) => ({
                      ...current,
                      [key]: event.target.value,
                    }))}
                  />
                ) : (
                  <input
                    type={type}
                    min={type === "number" ? "0" : undefined}
                    step={type === "number" ? "0.1" : undefined}
                    value={description[key]}
                    onChange={(event) => setDescription((current) => ({
                      ...current,
                      [key]: event.target.value,
                    }))}
                  />
                )}
              </label>
            ))}
          </div>
        )}

        {localError && <p className="candidate-doc-local-error" role="alert">{localError}</p>}
        <div className="candidate-editor-actions">
          <button className="btn" type="submit" disabled={saving}>
            {saving ? "Enregistrement…" : "Enregistrer les corrections"}
          </button>
          <button
            className="btn btn-light"
            type="button"
            disabled={saving}
            onClick={() => void onDownload(document)}
          >
            Télécharger l’original
          </button>
        </div>
      </form>

      {document.extracted_text && (
        <details className="candidate-extracted-text">
          <summary>Afficher le texte extrait</summary>
          <pre>{document.extracted_text}</pre>
        </details>
      )}
    </article>
  );
}

export default function CandidateDocuments() {
  const [candidateToken, setCandidateToken] = useState<string | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [registerMode, setRegisterMode] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  const [documents, setDocuments] = useState<CandidateDocument[]>([]);
  const [totalDocuments, setTotalDocuments] = useState(0);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [docType, setDocType] = useState<CandidateDocumentType>("transcript");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const storedToken = tokenStore.get();
    if (storedToken && tokenRole(storedToken) === "candidate") setCandidateToken(storedToken);
    setAuthReady(true);
  }, []);

  const loadDocuments = useCallback(async (page = 1, append = false) => {
    if (!candidateToken) return;
    setLoading(true);
    setError(null);
    try {
      const result = await candidateDocumentsApi.list(page);
      setDocuments((current) => append ? [...current, ...result.items] : result.items);
      setTotalDocuments(result.total);
    } catch (caught) {
      const apiError = toApiError(caught);
      setError(apiError);
      if (apiError.status === 401) {
        tokenStore.clear();
        setCandidateToken(null);
      }
    } finally {
      setLoading(false);
    }
  }, [candidateToken]);

  useEffect(() => {
    if (candidateToken) void loadDocuments();
  }, [candidateToken, loadDocuments]);

  async function submitAccess(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAuthBusy(true);
    setError(null);
    setNotice(null);
    try {
      if (registerMode) await authApi.register(fullName, email, password);
      const result = await authApi.login(email, password);
      if (result.user.role !== "candidate") {
        throw new ApiError(403, "FORBIDDEN", "Connectez-vous avec un compte candidat.");
      }
      tokenStore.set(result.access_token);
      setCandidateToken(result.access_token);
      setPassword("");
      setNotice("Connexion réussie.");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setAuthBusy(false);
    }
  }

  async function uploadDocument(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) {
      setError(new ApiError(422, "VALIDATION_ERROR", "Choisissez un fichier à déposer."));
      return;
    }
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const created = await candidateDocumentsApi.upload(docType, file);
      setDocuments((current) => [created, ...current]);
      setTotalDocuments((current) => current + 1);
      setFile(null);
      if (fileInput.current) fileInput.current.value = "";
      setNotice("Document déposé. Vérifiez les informations extraites et corrigez-les si nécessaire.");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setUploading(false);
    }
  }

  async function correctDocument(id: string, extractedData: Record<string, unknown>) {
    setSavingId(id);
    setError(null);
    setNotice(null);
    try {
      const updated = await candidateDocumentsApi.correct(id, extractedData);
      setDocuments((current) => current.map((document) => document.id === id ? updated : document));
      setNotice("Corrections enregistrées.");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setSavingId(null);
    }
  }

  async function downloadDocument(document: CandidateDocument) {
    setError(null);
    try {
      const blob = await candidateDocumentsApi.download(document.id);
      const url = URL.createObjectURL(blob);
      const link = window.document.createElement("a");
      link.href = url;
      link.download = document.original_filename;
      window.document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (caught) {
      setError(toApiError(caught));
    }
  }

  function signOut() {
    tokenStore.clear();
    setCandidateToken(null);
    setDocuments([]);
    setTotalDocuments(0);
    setError(null);
    setNotice("Vous êtes déconnecté.");
  }

  if (!authReady) return <p className="muted" role="status">Chargement de l’espace candidat…</p>;

  return (
    <section className="candidate-documents">
      <header className="page-intro">
        <h1>Espace candidat</h1>
        <p>Déposez vos relevés et descriptifs de matières, vérifiez l’extraction et corrigez les informations si besoin.</p>
      </header>

      {error && <ErrorBanner error={error} onRetry={candidateToken ? () => void loadDocuments() : undefined} />}
      {notice && <p className="banner banner-ok" role="status">{notice}</p>}

      {!candidateToken ? (
        <section className="card candidate-access">
          <div className="candidate-access-heading">
            <div>
              <h2>{registerMode ? "Créer un compte candidat" : "Connexion candidat"}</h2>
              <p className="muted">Connectez-vous pour déposer et gérer vos documents académiques.</p>
            </div>
            <div className="segmented" aria-label="Mode d’accès">
              <button
                className="segmented-option"
                type="button"
                aria-pressed={!registerMode}
                onClick={() => { setRegisterMode(false); setError(null); }}
              >
                Connexion
              </button>
              <button
                className="segmented-option"
                type="button"
                aria-pressed={registerMode}
                onClick={() => { setRegisterMode(true); setError(null); }}
              >
                Inscription
              </button>
            </div>
          </div>
          <form className="candidate-auth-form" onSubmit={submitAccess}>
            {registerMode && (
              <label className="field">
                Nom complet
                <input
                  autoComplete="name"
                  required
                  minLength={3}
                  value={fullName}
                  onChange={(event) => setFullName(event.target.value)}
                />
              </label>
            )}
            <label className="field">
              Adresse e-mail
              <input
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </label>
            <label className="field">
              Mot de passe
              <input
                type="password"
                autoComplete={registerMode ? "new-password" : "current-password"}
                required
                minLength={registerMode ? 8 : undefined}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </label>
            <button className="btn" type="submit" disabled={authBusy}>
              {authBusy ? "Veuillez patienter…" : registerMode ? "Créer mon compte" : "Se connecter"}
            </button>
          </form>
        </section>
      ) : (
        <>
          <div className="candidate-session-bar">
            <span className="muted small">Session candidat active</span>
            <button className="btn btn-light btn-sm" type="button" onClick={signOut}>Se déconnecter</button>
          </div>

          <section className="card candidate-upload">
            <div>
              <h2>Déposer un document</h2>
              <p className="muted small">
                Formats acceptés : PDF, JPEG et PNG. Les PDF scannés et les images ne sont pas lus automatiquement (pas d’OCR).
              </p>
            </div>
            <form className="candidate-upload-form" onSubmit={uploadDocument}>
              <label className="field">
                Type de document
                <select value={docType} onChange={(event) => setDocType(event.target.value as CandidateDocumentType)}>
                  <option value="transcript">Relevé de notes</option>
                  <option value="subject_description">Descriptif de matières</option>
                </select>
              </label>
              <label className="field">
                Fichier
                <input
                  ref={fileInput}
                  aria-label="Fichier du document"
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                  required
                  onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                />
              </label>
              {file && (
                <p className="candidate-file-info muted small">
                  {file.name} · {(file.size / 1024 / 1024).toFixed(2)} Mio
                </p>
              )}
              <button className="btn" type="submit" disabled={uploading || !file}>
                {uploading ? "Dépôt en cours…" : "Déposer le document"}
              </button>
            </form>
          </section>

          <section className="candidate-document-list">
            <div className="candidate-list-heading">
              <h2>Mes documents académiques</h2>
              <button className="btn btn-light btn-sm" type="button" onClick={() => void loadDocuments()} disabled={loading}>
                {loading ? "Actualisation…" : "Actualiser"}
              </button>
            </div>
            {loading && documents.length === 0 ? (
              <p className="muted" role="status">Chargement des documents…</p>
            ) : documents.length === 0 ? (
              <p className="card empty">Vous n’avez pas encore déposé de document.</p>
            ) : (
              <div className="candidate-document-stack">
                {documents.map((document) => (
                  <DocumentEditor
                    key={document.id}
                    document={document}
                    saving={savingId === document.id}
                    onCorrect={correctDocument}
                    onDownload={downloadDocument}
                  />
                ))}
              </div>
            )}
            {documents.length < totalDocuments && (
              <button
                className="btn btn-light"
                type="button"
                disabled={loading}
                onClick={() => void loadDocuments(Math.floor(documents.length / 100) + 1, true)}
              >
                {loading ? "Chargement…" : "Charger plus de documents"}
              </button>
            )}
          </section>
        </>
      )}
    </section>
  );
}
