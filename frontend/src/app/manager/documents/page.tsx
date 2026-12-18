"use client";

import { useState } from "react";
import RequireAccount from "@/components/auth/RequireAccount";
import BackLink from "@/components/manager/BackLink";
import ErrorBanner from "@/components/ErrorBanner";
import Pagination from "@/components/ui/Pagination";
import { catalogApi, documentsApi } from "@/lib/api/services";
import { useApi } from "@/lib/api/useApi";
import { MANAGER_ROLES } from "@/lib/auth/roles";
import { useSession } from "@/lib/auth/useSession";
import { useDebounced } from "@/lib/useDebounced";
import type { OfficialDocumentStatus, OfficialDocumentType } from "@/types/api";

const READ_ROLES = ["admin", ...MANAGER_ROLES, "direction"];
const SIZE = 20;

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
  const [text, setText] = useState("");
  const q = useDebounced(text);
  const [programId, setProgramId] = useState("");
  const [docType, setDocType] = useState<OfficialDocumentType | "">("");
  const [status, setStatus] = useState<OfficialDocumentStatus | "">("");
  const [page, setPage] = useState(1);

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
      </div>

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
    </>
  );
}
