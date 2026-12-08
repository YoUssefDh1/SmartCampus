"use client";

import { DeleteIcon } from "@/components/ui/ActionIcons";
import Banner from "@/components/ui/Banner";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { candidateDocumentsApi } from "@/lib/api/services";
import { ApiError } from "@/lib/api/errors";
import type {
  CandidateDocument,
  CandidateDocumentType,
} from "@/types/api";
import ErrorBanner from "@/components/ErrorBanner";
import Modal from "@/components/ui/Modal";
import { notifyDossierChanged } from "@/lib/candidate/dossierEvents";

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

// Champs lisibles du descriptif. Le texte brut lu dans le fichier (« description ») n'est pas montré :
// il reste enregistré tel quel et sert seulement à la pré-analyse quand le contenu manque.
const DESCRIPTION_FIELDS = [
  ["course_name", "Intitulé de la matière", "text"],
  ["objectives", "Objectifs", "textarea"],
  ["content", "Contenu", "textarea"],
  ["hours", "Volume horaire", "number"],
  ["credits", "Crédits", "number"],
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
  onDelete,
}: {
  document: CandidateDocument;
  saving: boolean;
  onCorrect: (id: string, data: Record<string, unknown>) => Promise<void>;
  onDownload: (document: CandidateDocument) => Promise<void>;
  onDelete: (document: CandidateDocument) => void;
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
        <Banner status="warning">{document.extraction_warning}</Banner>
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
                    rows={3}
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
            className="btn btn-light action-download"
            type="button"
            disabled={saving}
            onClick={() => void onDownload(document)}
          >
            Télécharger l’original
          </button>
          <button
            className="btn btn-ghost danger candidate-editor-delete action-delete"
            type="button"
            disabled={saving}
            onClick={() => onDelete(document)}
          >
            <DeleteIcon />
            <span className="action-delete-label">Supprimer le document</span>
          </button>
        </div>
      </form>

    </article>
  );
}

// Rendu uniquement pour un candidat connecté (voir RequireAccount dans app/candidate/page.tsx).
export default function CandidateDocuments() {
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
  const [dragging, setDragging] = useState(false);
  const [deleting, setDeleting] = useState<CandidateDocument | null>(null);
  const [removing, setRemoving] = useState(false);

  const loadDocuments = useCallback(async (page = 1, append = false) => {
    setLoading(true);
    setError(null);
    try {
      const result = await candidateDocumentsApi.list(page);
      setDocuments((current) => append ? [...current, ...result.items] : result.items);
      setTotalDocuments(result.total);
    } catch (caught) {
      // Session expirée : le client ferme la session et RequireAccount renvoie vers la connexion.
      setError(toApiError(caught));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDocuments();
    // Retour sur l'onglet : la liste se remet à jour seule (extraction terminée entre-temps).
    const refresh = () => { if (document.visibilityState === "visible") void loadDocuments(); };
    document.addEventListener("visibilitychange", refresh);
    return () => document.removeEventListener("visibilitychange", refresh);
  }, [loadDocuments]);

  async function deleteDocument() {
    if (!deleting) return;
    setRemoving(true);
    setError(null);
    setNotice(null);
    try {
      await candidateDocumentsApi.remove(deleting.id);
      setDocuments((current) => current.filter((item) => item.id !== deleting.id));
      setTotalDocuments((current) => Math.max(0, current - 1));
      setNotice(`« ${deleting.original_filename} » a été supprimé.`);
      notifyDossierChanged();
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setRemoving(false);
      setDeleting(null);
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
      notifyDossierChanged();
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

  return (
    <section className="candidate-documents">
      <header className="page-intro">
        <h2>Mes documents</h2>
        <p>Relevés de notes et descriptifs de matières, que l&apos;établissement consulte pour étudier votre demande.</p>
      </header>

      {error && <ErrorBanner error={error} onRetry={() => void loadDocuments()} />}
      {notice && <Banner status="success">{notice}</Banner>}

      <section className="card candidate-upload">
        <div>
          <h3>Déposer un document</h3>
          <p className="muted small">
            PDF, JPEG ou PNG. Les matières d&apos;un PDF créé par ordinateur sont lues automatiquement ;
            pour un scan ou une photo, vous les saisirez après le dépôt.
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
          <div className="field">
            <span>Fichier</span>
            <label
              className={`file-drop${dragging ? " file-drop-active" : ""}`}
              onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                const dropped = event.dataTransfer.files?.[0];
                if (dropped) setFile(dropped);
              }}
            >
              <input
                ref={fileInput}
                className="file-drop-input"
                aria-label="Fichier du document"
                type="file"
                accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              />
              <span className="file-drop-button">Choisir un fichier</span>
              <span className="file-drop-name">
                {file ? `${file.name} · ${(file.size / 1024 / 1024).toFixed(2)} Mo` : <span className="file-drop-hint">ou glissez-le ici</span>}
              </span>
            </label>
          </div>
          <button className="btn" type="submit" disabled={uploading || !file}>
            {uploading ? "Dépôt en cours…" : "Déposer le document"}
          </button>
        </form>
      </section>

      <section className="candidate-document-list">
        <div className="candidate-list-heading">
          <h3>Documents déposés{totalDocuments > 0 ? ` (${totalDocuments})` : ""}</h3>
        </div>
        {loading && documents.length === 0 ? (
          <p className="muted loading-status" role="status">Chargement des documents…</p>
        ) : documents.length === 0 ? (
          <p className="card empty">Aucun document pour l&apos;instant : votre dernier relevé de notes est le plus utile.</p>
        ) : (
          <div className="candidate-document-stack">
            {documents.map((document) => (
              <DocumentEditor
                key={document.id}
                document={document}
                saving={savingId === document.id}
                onCorrect={correctDocument}
                onDownload={downloadDocument}
                onDelete={setDeleting}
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

      {deleting && (
        <Modal title="Supprimer ce document ?" onClose={() => setDeleting(null)}>
          <p>
            « {deleting.original_filename} » et les matières lues seront effacés. L&apos;établissement ne
            pourra plus le consulter.
          </p>
          <div className="modal-actions">
            <button className="btn btn-light" type="button" onClick={() => setDeleting(null)}>Garder</button>
            <button className="btn btn-danger" type="button" disabled={removing} onClick={() => void deleteDocument()}>
              {removing ? "Suppression…" : "Supprimer"}
            </button>
          </div>
        </Modal>
      )}
    </section>
  );
}
