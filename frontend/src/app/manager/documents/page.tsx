"use client";

import { useEffect, useState, type FormEvent } from "react";
import RequireAccount from "@/components/auth/RequireAccount";
import BackLink from "@/components/manager/BackLink";
import ErrorBanner from "@/components/ErrorBanner";
import Banner from "@/components/ui/Banner";
import Modal from "@/components/ui/Modal";
import Pagination from "@/components/ui/Pagination";
import { confirmAction } from "@/components/ui/Feedback";
import { notify } from "@/components/ui/Snackbar";
import { ApiError } from "@/lib/api/errors";
import { catalogApi, documentsApi } from "@/lib/api/services";
import { useApi } from "@/lib/api/useApi";
import { MANAGER_ROLES } from "@/lib/auth/roles";
import { useSession } from "@/lib/auth/useSession";
import { useDebounced } from "@/lib/useDebounced";
import type {
  OfficialDocument, OfficialDocumentIndexingJob, OfficialDocumentIndexingStatus,
  OfficialDocumentIndexingStep, OfficialDocumentStatus, OfficialDocumentType, OfficialDocumentVersion,
} from "@/types/api";

const READ_ROLES = ["admin", ...MANAGER_ROLES, "direction"];
const WRITE_ROLES = ["admin", ...MANAGER_ROLES];
const SIZE = 20;
const MAX_FILE_BYTES = 10 * 1024 * 1024;
const ACCEPTED_EXTENSIONS = /\.(pdf|docx|md|txt)$/i;
const ACCEPTED_MIME_TYPES = new Set([
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "text/markdown",
  "text/plain",
]);

const DOCUMENT_TYPES: Record<OfficialDocumentType, string> = {
  brochure: "Brochure",
  regulation: "Règlement",
  curriculum: "Programme",
  admission_conditions: "Conditions d'admission",
  equivalence_rules: "Règles d'équivalence",
  other: "Autre",
};

const DOCUMENT_STATUSES: Record<OfficialDocumentStatus, string> = {
  draft: "Brouillon",
  active: "Publié",
  archived: "Archivé",
  deleted: "Retiré",
};

const INDEXING_STATUSES: Record<OfficialDocumentIndexingStatus, string> = {
  queued: "En attente",
  running: "En cours",
  succeeded: "Synchronisé",
  failed: "Échec",
  cancelled: "Annulé",
};

const INDEXING_STEPS: Record<OfficialDocumentIndexingStep, string> = {
  extract: "Extraction",
  chunk: "Découpage",
  embed: "Calcul des embeddings",
  index: "Indexation",
  cleanup: "Nettoyage",
};

function statusBadge(status: OfficialDocumentStatus) {
  const badge = status === "active" ? "badge-visible"
    : status === "draft" ? "badge-draft"
      : status === "archived" ? "badge-archived" : "badge-expired";
  return <span className={`badge ${badge}`}>{DOCUMENT_STATUSES[status]}</span>;
}

function formatBytes(bytes: number | null) {
  if (bytes === null) return "—";
  if (bytes < 1024) return `${bytes} o`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} Ko`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} Mo`;
}

function formatDate(value: string | null) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric" }).format(date);
}

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

function validateOfficialFile(file: File): ApiError | null {
  if (!ACCEPTED_EXTENSIONS.test(file.name)) {
    return new ApiError(415, "UNSUPPORTED_MEDIA_TYPE",
      "Formats acceptés : PDF, DOCX, Markdown (.md) et texte UTF-8 (.txt).");
  }
  if (file.type && !ACCEPTED_MIME_TYPES.has(file.type)) {
    return new ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Le type MIME du fichier n'est pas accepté.");
  }
  if (file.size > MAX_FILE_BYTES) {
    return new ApiError(413, "FILE_TOO_LARGE", "Le fichier dépasse la taille maximale de 10 Mo.");
  }
  return null;
}

export default function DocumentsPage() {
  return (
    <RequireAccount roles={READ_ROLES}>
      <DocumentsManager />
    </RequireAccount>
  );
}

function DocumentsManager() {
  const role = useSession()?.user.role ?? "";
  const isAdmin = role === "admin" || role === "direction";
  const canWrite = WRITE_ROLES.includes(role);
  const [text, setText] = useState("");
  const q = useDebounced(text);
  const [programId, setProgramId] = useState("");
  const [docType, setDocType] = useState<OfficialDocumentType | "">("");
  const [status, setStatus] = useState<OfficialDocumentStatus | "">("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [warning, setWarning] = useState<string | null>(null);
  const [selected, setSelected] = useState<OfficialDocument | null>(null);

  const { data, error, loading, reload } = useApi(
    () => documentsApi.list({
      q: q || undefined,
      program_id: programId || undefined,
      doc_type: docType || undefined,
      status: status || undefined,
      page,
      size: SIZE,
    }),
    [q, programId, docType, status, page],
  );
  const programs = useApi(
    () => catalogApi.programs.list({ size: 100, sort: "name" }),
    [],
  );

  return (
    <>
      <BackLink />
      <div className="page-intro">
        <h1>Documents officiels</h1>
        <p className="muted">Gérer les documents officiels des formations et leur synchronisation avec l'assistant.</p>
      </div>

      <div className="filters">
        <input
          className="search"
          type="search"
          placeholder="Rechercher un titre, une formation ou un fichier…"
          value={text}
          onChange={(event) => { setText(event.target.value); setPage(1); }}
        />
        <select
          value={programId}
          onChange={(event) => { setProgramId(event.target.value); setPage(1); }}
          aria-label="Formation"
        >
          <option value="">Toutes les formations</option>
          {programs.data?.items.map((program) => (
            <option key={program.id} value={program.id}>
              {isAdmin ? `${program.school} · ` : ""}{program.name}
            </option>
          ))}
        </select>
        <select
          value={docType}
          onChange={(event) => {
            setDocType(event.target.value as OfficialDocumentType | "");
            setPage(1);
          }}
          aria-label="Type de document"
        >
          <option value="">Tous les types</option>
          {Object.entries(DOCUMENT_TYPES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <select
          value={status}
          onChange={(event) => {
            setStatus(event.target.value as OfficialDocumentStatus | "");
            setPage(1);
          }}
          aria-label="Statut"
        >
          <option value="">Tous les statuts</option>
          {Object.entries(DOCUMENT_STATUSES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        {canWrite && <button className="btn" onClick={() => setCreating(true)}>+ Nouveau document</button>}
      </div>

      {warning && <Banner status="warning">{warning}</Banner>}
      {(error || programs.error) && (
        <ErrorBanner error={error ?? programs.error!} onRetry={error ? reload : programs.reload} />
      )}

      <div className="table-wrap">
        <table className="table table-stack">
          <thead>
            <tr>
              <th>Document</th>
              {isAdmin && <th>École</th>}
              <th>Formation</th>
              <th>Type</th>
              <th>Statut</th>
              <th>Fichier</th>
              <th>Mis à jour</th>
              {canWrite && <th><span className="sr-only">Actions</span></th>}
            </tr>
          </thead>
          <tbody>
            {data?.items.map((document) => (
              <tr key={document.id}>
                <td data-label="Document">
                  <strong>{document.title}</strong>
                  {document.description && <div className="muted small">{document.description}</div>}
                </td>
                {isAdmin && <td data-label="École">{document.school}</td>}
                <td data-label="Formation">
                  <strong>{document.program_name}</strong>
                  <div className="code">{document.program_code}</div>
                </td>
                <td data-label="Type">{DOCUMENT_TYPES[document.doc_type]}</td>
                <td data-label="Statut">{statusBadge(document.status)}</td>
                <td data-label="Fichier">
                  {document.original_filename}
                  {document.current_size_bytes !== null && (
                    <div className="muted small">{formatBytes(document.current_size_bytes)}</div>
                  )}
                </td>
                <td data-label="Mis à jour">{formatDate(document.updated_at)}</td>
                {canWrite && (
                  <td className="actions">
                    <button className="btn btn-ghost btn-sm" onClick={() => setSelected(document)}>Gérer</button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
        {loading && !data && <div className="empty loading-status" role="status">Chargement des documents…</div>}
        {data && data.items.length === 0 && (
          <div className="empty">Aucun document ne correspond à ces critères.</div>
        )}
      </div>

      {data && <Pagination page={page} size={SIZE} total={data.total} onChange={setPage} />}
      {creating && (
        <DocumentCreateModal
          programs={programs.data?.items ?? []}
          isAdmin={isAdmin}
          onClose={() => setCreating(false)}
          onCreated={(created) => {
            setCreating(false);
            setWarning(created.extraction_warning);
            reload();
          }}
        />
      )}
      {selected && canWrite && (
        <DocumentManagerModal
          document={selected}
          programs={programs.data?.items ?? []}
          isAdmin={isAdmin}
          onClose={() => setSelected(null)}
          onChanged={(updated) => {
            setSelected(updated);
            reload();
          }}
          onRemoved={() => {
            setSelected(null);
            reload();
          }}
        />
      )}
    </>
  );
}

function DocumentManagerModal({ document, programs, isAdmin, onClose, onChanged, onRemoved }: {
  document: OfficialDocument;
  programs: { id: string; name: string; school: string }[];
  isAdmin: boolean;
  onClose: () => void;
  onChanged: (document: OfficialDocument) => void;
  onRemoved: () => void;
}) {
  const [title, setTitle] = useState(document.title);
  const [description, setDescription] = useState(document.description ?? "");
  const [docType, setDocType] = useState(document.doc_type);
  const [programId, setProgramId] = useState(document.program_id);
  const [versions, setVersions] = useState<OfficialDocumentVersion[]>([]);
  const [indexingDocument, setIndexingDocument] = useState(document);
  const [indexingJobs, setIndexingJobs] = useState<OfficialDocumentIndexingJob[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [language, setLanguage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    let active = true;
    documentsApi.versions(document.id)
      .then((items) => { if (active) setVersions(items); })
      .catch((caught) => { if (active) setError(toApiError(caught)); });
    return () => { active = false; };
  }, [document.id]);

  useEffect(() => {
    setIndexingDocument(document);
  }, [document]);

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const [latest, jobs] = await Promise.all([
          documentsApi.get(document.id),
          documentsApi.indexingJobs(document.id),
        ]);
        if (active) {
          setIndexingDocument(latest);
          setIndexingJobs(jobs);
        }
      } catch (caught) {
        if (active) setError(toApiError(caught));
      }
    };
    void refresh();
    const polling = ["queued", "running"].includes(indexingDocument.indexing_status ?? "")
      ? window.setInterval(() => void refresh(), 5000)
      : null;
    return () => {
      active = false;
      if (polling !== null) window.clearInterval(polling);
    };
  }, [document.id, indexingDocument.indexing_status]);

  async function saveMetadata(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const updated = await documentsApi.update(document.id, {
        title: title.trim(),
        description: description.trim() || null,
        doc_type: docType,
        program_id: programId,
      });
      onChanged(updated);
      notify("Métadonnées enregistrées.");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setBusy(false);
    }
  }

  async function addVersion() {
    if (!file) return;
    const validationError = validateOfficialFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const added = await documentsApi.addVersion(document.id, file, language.trim() || null);
      setVersions((current) => [added, ...current]);
      setFile(null);
      setLanguage("");
      notify("Nouvelle version ajoutée.");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setBusy(false);
    }
  }

  async function publish(versionId: string) {
    setBusy(true);
    setError(null);
    try {
      onChanged(await documentsApi.publish(document.id, versionId));
      setVersions(await documentsApi.versions(document.id));
      notify("Version publiée.");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setBusy(false);
    }
  }

  async function reindex() {
    setBusy(true);
    setError(null);
    try {
      const job = await documentsApi.reindex(document.id);
      setIndexingDocument((current) => ({ ...current, indexing_status: job.status }));
      setIndexingJobs((current) => [job, ...current]);
      notify("Réindexation demandée.");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setBusy(false);
    }
  }

  async function download(versionId?: string) {
    setError(null);
    try {
      const blob = await documentsApi.download(document.id, versionId);
      const url = URL.createObjectURL(blob);
      const link = window.document.createElement("a");
      link.href = url;
      link.download = versionId
        ? versions.find((version) => version.id === versionId)?.original_filename ?? document.original_filename
        : document.original_filename;
      window.document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (caught) {
      setError(toApiError(caught));
    }
  }

  async function remove() {
    if (!(await confirmAction({
      title: "Retirer ce document ?",
      message: "Le document sera retiré de l'assistant, mais son historique sera conservé.",
      confirmLabel: "Retirer",
      danger: true,
    }))) return;
    setBusy(true);
    setError(null);
    try {
      await documentsApi.remove(document.id);
      onRemoved();
      notify("Document retiré.");
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal title={document.title} onClose={onClose} wide closeOnBackdrop={false}>
      {error && <ErrorBanner error={error} />}
      <form onSubmit={saveMetadata}>
        <div className="form-grid">
          <label className="field full">
            <span>Titre *</span>
            <input value={title} onChange={(event) => setTitle(event.target.value)} required maxLength={250} />
          </label>
          <label className="field full">
            <span>Formation *</span>
            <select value={programId} onChange={(event) => setProgramId(event.target.value)} required>
              {programs.map((program) => (
                <option key={program.id} value={program.id}>
                  {isAdmin ? `${program.school} · ` : ""}{program.name}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Type *</span>
            <select value={docType} onChange={(event) => setDocType(event.target.value as OfficialDocumentType)}>
              {Object.entries(DOCUMENT_TYPES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="field full">
            <span>Description</span>
            <textarea value={description} onChange={(event) => setDescription(event.target.value)} maxLength={5000} />
          </label>
        </div>
        <div className="form-actions">
          <button type="submit" className="btn" disabled={busy}>Enregistrer les métadonnées</button>
        </div>
      </form>

      <section className="stack">
        <h3>Versions</h3>
        {versions.map((version) => (
          <div className="card" key={version.id}>
            <div className="spread">
              <div>
                <strong>Version {version.version_number}</strong>
                {version.is_current && <span className="badge badge-visible">Active</span>}
                <div className="muted small">{version.original_filename} · {formatBytes(version.size_bytes)}</div>
                <div className="muted small">{formatDate(version.uploaded_at)}</div>
              </div>
              <div className="row">
                <button className="btn btn-light btn-sm" onClick={() => void download(version.id)}>Télécharger</button>
                {!version.is_current && (
                  <button className="btn btn-sm" onClick={() => void publish(version.id)} disabled={busy}>Publier</button>
                )}
              </div>
            </div>
            {version.extraction_warning && <Banner status="warning">{version.extraction_warning}</Banner>}
          </div>
        ))}

        <div className="form-grid">
          <label className="field full">
            <span>Nouvelle version *</span>
            <input
              type="file"
              accept=".pdf,.docx,.md,.txt"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
          </label>
          <label className="field">
            <span>Langue</span>
            <input value={language} onChange={(event) => setLanguage(event.target.value)} maxLength={20} />
          </label>
        </div>
        <button className="btn" onClick={() => void addVersion()} disabled={busy || !file}>
          {busy ? "Traitement…" : "Ajouter une version"}
        </button>
      </section>

      <section className="stack">
        <h3>Synchronisation avec l'assistant</h3>
        <div className="spread">
          <div>
            <strong>{indexingDocument.indexing_status
              ? INDEXING_STATUSES[indexingDocument.indexing_status]
              : "Jamais synchronisé"}</strong>
            {indexingDocument.indexing_status === "running" && indexingDocument.indexing_message && (
              <div className="muted small">{indexingDocument.indexing_message}</div>
            )}
            {indexingDocument.indexing_finished_at && (
              <div className="muted small">Dernière tentative : {formatDate(indexingDocument.indexing_finished_at)}</div>
            )}
          </div>
          {indexingDocument.indexing_status === "failed" && (
            <button className="btn btn-light" onClick={() => void reindex()} disabled={busy}>Réindexer</button>
          )}
        </div>
        {indexingDocument.indexing_status === "failed" && indexingDocument.indexing_message && (
          <Banner status="error">{indexingDocument.indexing_message}</Banner>
        )}
        {indexingJobs[0]?.current_step && (
          <p className="muted small">Étape actuelle : {INDEXING_STEPS[indexingJobs[0].current_step]}</p>
        )}
        {indexingJobs.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Action</th><th>État</th><th>Étape</th><th>Résultat</th></tr></thead>
              <tbody>
                {indexingJobs.slice(0, 10).map((job) => (
                  <tr key={job.id}>
                    <td>{job.action}</td>
                    <td>{INDEXING_STATUSES[job.status]}</td>
                    <td>{job.current_step ? INDEXING_STEPS[job.current_step] : "—"}</td>
                    <td>
                      {job.passages_count !== null ? `${job.passages_count} passage${job.passages_count > 1 ? "s" : ""}` : job.last_error ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="form-actions">
        <button type="button" className="btn btn-light" onClick={onClose}>Fermer</button>
        <button type="button" className="btn btn-danger" onClick={() => void remove()} disabled={busy}>Retirer</button>
      </div>
    </Modal>
  );
}

function DocumentCreateModal({ programs, isAdmin, onClose, onCreated }: {
  programs: { id: string; name: string; school: string }[];
  isAdmin: boolean;
  onClose: () => void;
  onCreated: (document: { extraction_warning: string | null }) => void;
}) {
  const [title, setTitle] = useState("");
  const [programId, setProgramId] = useState("");
  const [docType, setDocType] = useState<OfficialDocumentType>("brochure");
  const [description, setDescription] = useState("");
  const [language, setLanguage] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!file) {
      setError(new ApiError(422, "VALIDATION_ERROR", "Choisissez un fichier à déposer."));
      return;
    }
    const validationError = validateOfficialFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }

    setBusy(true);
    try {
      const created = await documentsApi.create({
        title: title.trim(),
        program_id: programId,
        doc_type: docType,
        description: description.trim() || null,
        language: language.trim() || null,
        file,
      });
      onCreated(created);
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal title="Nouveau document officiel" onClose={onClose} wide closeOnBackdrop={false}>
      <form onSubmit={submit}>
        {error && <ErrorBanner error={error} />}
        <div className="form-grid">
          <label className="field full">
            <span>Formation *</span>
            <select value={programId} onChange={(event) => setProgramId(event.target.value)} required>
              <option value="" disabled>Choisir une formation…</option>
              {programs.map((program) => (
                <option key={program.id} value={program.id}>
                  {isAdmin ? `${program.school} · ` : ""}{program.name}
                </option>
              ))}
            </select>
          </label>
          <label className="field full">
            <span>Titre *</span>
            <input value={title} onChange={(event) => setTitle(event.target.value)} required minLength={1} maxLength={250} />
          </label>
          <label className="field">
            <span>Type *</span>
            <select value={docType} onChange={(event) => setDocType(event.target.value as OfficialDocumentType)}>
              {Object.entries(DOCUMENT_TYPES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="field">
            <span>Langue</span>
            <input value={language} onChange={(event) => setLanguage(event.target.value)} maxLength={20} placeholder="fr, en…" />
          </label>
          <label className="field full">
            <span>Description</span>
            <textarea value={description} onChange={(event) => setDescription(event.target.value)} maxLength={5000} />
          </label>
          <label className="field full">
            <span>Fichier *</span>
            <input
              type="file"
              accept=".pdf,.docx,.md,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/markdown,text/plain"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              required
            />
            <span className="hint">PDF, DOCX, Markdown ou texte UTF-8 · 10 Mo maximum</span>
          </label>
        </div>
        <div className="form-actions">
          <button type="button" className="btn btn-light" onClick={onClose} disabled={busy}>Annuler</button>
          <button type="submit" className="btn" disabled={busy}>
            {busy ? "Dépôt en cours…" : "Ajouter le document"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
