"use client";

import { useCallback, useEffect, useState } from "react";
import { candidateEquivalenceApi } from "@/lib/api/services";
import { ApiError } from "@/lib/api/errors";
import type { EquivalenceReport, EquivalenceReportStatus } from "@/types/api";
import ErrorBanner from "@/components/ErrorBanner";
import Modal from "@/components/ui/Modal";
import BackLink from "@/components/manager/BackLink";
import { formatDay } from "@/lib/dates";

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

function formatNumber(value: number | null, suffix = ""): string {
  return value === null
    ? "Non renseigné"
    : `${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }).format(value)}${suffix}`;
}

function statusLabel(status: EquivalenceReportStatus): string {
  switch (status) {
    case "to_review": return "À examiner";
    case "validated": return "Validé";
    case "refused": return "Refusé";
  }
}

function ReportCard({
  report,
  saving,
  onDecision,
}: {
  report: EquivalenceReport;
  saving: boolean;
  onDecision: (report: EquivalenceReport, status: "validated" | "refused", comment: string) => Promise<void>;
}) {
  const [comment, setComment] = useState("");
  const [pending, setPending] = useState<"validated" | "refused" | null>(null);
  const [commentError, setCommentError] = useState(false);
  const commentId = `decision-comment-${report.id}`;

  function ask(status: "validated" | "refused") {
    // Un refus doit être motivé : le candidat lira ce commentaire.
    if (status === "refused" && !comment.trim()) {
      setCommentError(true);
      document.getElementById(commentId)?.focus();
      return;
    }
    setCommentError(false);
    setPending(status);
  }

  return (
    <article className="card equivalence-review-card">
      <header className="equivalence-review-heading">
        <div>
          <h2>{report.program_name}</h2>
          <p className="muted small">
            {report.specialty_name ?? "Tronc commun"} · programme {report.academic_year}
          </p>
        </div>
        <span className={`tag equivalence-review-status equivalence-review-status-${report.status}`}>
          {statusLabel(report.status)}
        </span>
      </header>

      <dl className="equivalence-review-candidate">
        <div><dt>Candidat</dt><dd>{report.candidate_name}</dd></div>
        <div><dt>Email</dt><dd>{report.candidate_email}</dd></div>
        <div><dt>Créé le</dt><dd>{formatDay(report.created_at)}</dd></div>
        <div><dt>Taux indicatif</dt><dd><strong>{formatNumber(report.indicator_percent, " %")}</strong></dd></div>
      </dl>

      <p className="muted small">
        {report.matched_subjects_count} correspondance(s) proposée(s) sur {report.official_subjects_count};
        {" "}{report.missing_subjects_count} matière(s) officielle(s) manquante(s).
      </p>

      <details className="equivalence-review-detail" open={report.status === "to_review"}>
        <summary>Détail du rapport</summary>
        <h3>Correspondances</h3>
        {report.matched_subjects.length === 0 ? (
          <p className="muted small">Aucune correspondance proposée.</p>
        ) : (
          <ul>
            {report.matched_subjects.map((match) => (
              <li key={`${match.official_subject_code}-${match.candidate_subject_name}`}>
                {match.candidate_subject_name} → {match.official_subject_name}
                {" · "}{formatNumber(match.score_percent, " %")}
              </li>
            ))}
          </ul>
        )}
        <h3>Matières manquantes</h3>
        {report.missing_subjects.length === 0 ? (
          <p className="muted small">Aucune matière manquante.</p>
        ) : (
          <ul>
            {report.missing_subjects.map((subject) => (
              <li key={subject.code}>{subject.name} · {formatNumber(subject.credits, " crédits")}</li>
            ))}
          </ul>
        )}
        {report.warnings.map((warning) => (
          <p className="candidate-equivalence-note" role="status" key={warning}>{warning}</p>
        ))}
      </details>

      {report.status === "to_review" ? (
        <div className="equivalence-review-decision">
          <div className="field">
            <label htmlFor={commentId}>Commentaire de décision</label>
            <textarea
              id={commentId}
              rows={3}
              maxLength={2000}
              value={comment}
              aria-invalid={commentError || undefined}
              aria-describedby={`${commentId}-hint`}
              onChange={(event) => { setComment(event.target.value); setCommentError(false); }}
            />
            <span id={`${commentId}-hint`} className={commentError ? "field-error" : "hint"}>
              {commentError ? "Expliquez le refus : le candidat verra ce commentaire." : "Facultatif pour une validation, obligatoire pour un refus."}
            </span>
          </div>
          <div className="equivalence-review-actions">
            <button className="btn" type="button" disabled={saving} onClick={() => ask("validated")}>
              {saving ? "Enregistrement…" : "Valider"}
            </button>
            <button className="btn btn-light" type="button" disabled={saving} onClick={() => ask("refused")}>
              Refuser
            </button>
          </div>
          {pending && (
            <Modal title={pending === "validated" ? "Valider ce rapport ?" : "Refuser ce rapport ?"} onClose={() => setPending(null)}>
              <p>
                {report.candidate_name} · {report.program_name}. La décision est définitive et sera visible
                par le candidat.
              </p>
              {comment.trim() && <p className="muted small">Commentaire : {comment.trim()}</p>}
              <div className="equivalence-review-actions">
                <button className="btn btn-light" type="button" onClick={() => setPending(null)}>Revenir</button>
                <button
                  className={pending === "validated" ? "btn" : "btn btn-danger"}
                  type="button"
                  onClick={() => { const status = pending; setPending(null); void onDecision(report, status, comment); }}
                >
                  {pending === "validated" ? "Confirmer la validation" : "Confirmer le refus"}
                </button>
              </div>
            </Modal>
          )}
        </div>
      ) : (
        <p className="equivalence-review-final" role="status">
          Rapport {statusLabel(report.status).toLowerCase()}
          {report.decided_by_name ? ` par ${report.decided_by_name}` : ""}
          {report.decision_comment ? ` — ${report.decision_comment}` : ""}
        </p>
      )}
    </article>
  );
}

export default function EquivalenceReportsManager() {
  const [reports, setReports] = useState<EquivalenceReport[]>([]);
  const [filter, setFilter] = useState<"all" | EquivalenceReportStatus>("to_review");
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await candidateEquivalenceApi.listForReview(filter === "all" ? undefined : filter);
      setReports(response.items);
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => { void loadReports(); }, [loadReports]);

  async function decide(
    report: EquivalenceReport,
    status: "validated" | "refused",
    decisionComment: string,
  ) {
    setSavingId(report.id);
    setError(null);
    setNotice(null);
    try {
      const updated = await candidateEquivalenceApi.decide(report.id, status, decisionComment);
      setReports((current) => current.map((item) => item.id === report.id ? updated : item));
      setNotice(`Rapport ${statusLabel(status).toLowerCase()}.`);
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setSavingId(null);
    }
  }

  return (
    <section className="equivalence-reports-manager">
      <BackLink />
      <header className="page-intro">
        <h1>Décisions d’équivalence</h1>
        <p>
          Examinez les rapports des candidats et enregistrez votre décision finale.
          Les responsables ne voient que les rapports des formations de leur école.
        </p>
      </header>

      {error && <ErrorBanner error={error} onRetry={() => void loadReports()} />}
      {notice && <p className="banner banner-ok" role="status">{notice}</p>}

      <div className="equivalence-report-filter">
        <label className="field">
          État
          <select value={filter} onChange={(event) => setFilter(event.target.value as typeof filter)}>
            <option value="to_review">À examiner</option>
            <option value="validated">Validés</option>
            <option value="refused">Refusés</option>
            <option value="all">Tous les états</option>
          </select>
        </label>
        <button className="btn btn-light" type="button" onClick={() => void loadReports()} disabled={loading}>
          {loading ? "Actualisation…" : "Actualiser"}
        </button>
      </div>

      {loading && reports.length === 0 ? (
        <p className="muted" role="status">Chargement des rapports…</p>
      ) : reports.length === 0 ? (
        <p className="card empty">
          {filter === "to_review" ? "Aucun rapport en attente : tout est à jour." : "Aucun rapport dans cet état."}
        </p>
      ) : (
        <div className="equivalence-report-list">
          {reports.map((report) => (
            <ReportCard key={report.id} report={report} saving={savingId === report.id} onDecision={decide} />
          ))}
        </div>
      )}
    </section>
  );
}
