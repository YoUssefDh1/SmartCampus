"use client";
// File des préinscriptions : le responsable voit ce qui attend, ouvre le dossier complet et rend
// une décision motivée que le candidat lira dans son espace.
import { useCallback, useEffect, useRef, useState } from "react";
import ErrorBanner from "@/components/ErrorBanner";
import BackLink from "@/components/manager/BackLink";
import Modal from "@/components/ui/Modal";
import Pagination from "@/components/ui/Pagination";
import { ApiError } from "@/lib/api/errors";
import { candidateEquivalenceApi, preregistrationReviewApi } from "@/lib/api/services";
import { preregStatusLabel, preregStatusTone } from "@/lib/candidate/status";
import { formatDay, formatSlot } from "@/lib/dates";
import { formatGrade, formatPhone } from "@/lib/format";
import { notifyError } from "@/components/ui/Snackbar";
import { useSession } from "@/lib/auth/useSession";
import type {
  EquivalenceReport, PreregistrationDecisionStatus, PreregistrationReview, PreregistrationReviewItem,
} from "@/types/api";

const SIZE = 20;
const WRITE_ROLES = ["admin", "iit_manager", "isb_manager"];

const FILTERS: { value: string; label: string; counted?: boolean }[] = [
  { value: "open", label: "En cours", counted: true },
  { value: "submitted", label: "Nouvelles demandes", counted: true },
  { value: "complement_required", label: "Complément demandé", counted: true },
  { value: "interviewed", label: "Entretien passé", counted: true },
  { value: "closed", label: "Décidées ou retirées" },
  { value: "", label: "Toutes" },
];
const SORTS = [
  { value: "oldest", label: "Plus anciennes d'abord" },
  { value: "newest", label: "Plus récentes d'abord" },
  { value: "program", label: "Par formation" },
] as const;
type Sort = (typeof SORTS)[number]["value"];

type Decision = {
  status: PreregistrationDecisionStatus; label: string; from: string[]; needsComment: boolean;
  final: boolean; tone: string;
};
/** Décisions possibles selon l'étape (même règle que le backend). */
const OPEN = ["submitted", "qcm_completed", "validated", "interview_scheduled", "interviewed", "complement_required"];
const DECISIONS: Decision[] = [
  { status: "validated", label: "Dossier recevable", from: ["submitted", "qcm_completed", "complement_required"], needsComment: false, final: false, tone: "btn btn-light" },
  { status: "complement_required", label: "Demander un complément", from: ["submitted", "qcm_completed", "validated", "interview_scheduled", "interviewed"], needsComment: true, final: false, tone: "btn btn-light" },
  { status: "accepted", label: "Accepter", from: OPEN, needsComment: false, final: true, tone: "btn btn-ok" },
  { status: "rejected", label: "Refuser", from: OPEN, needsComment: true, final: true, tone: "btn btn-danger" },
];

const DOC_TYPES: Record<string, string> = { transcript: "Relevé de notes", subject_description: "Descriptif de matières" };
const INTERVIEW_STATUS: Record<string, string> = {
  proposed: "À confirmer", confirmed: "Confirmé", cancelled: "Annulé", completed: "Passé", no_show: "Candidat absent",
};
const ASSESSMENT: Record<string, { label: string; tone: string }> = {
  favorable: { label: "Avis favorable", tone: "ok" },
  reserved: { label: "Avis réservé", tone: "warn" },
  unfavorable: { label: "Avis défavorable", tone: "bad" },
};
// Une pré-analyse est « retenue » ou non comme référence : ce n'est pas une décision d'admission.
const REPORT_STATUS: Record<string, string> = { to_review: "À examiner", validated: "Retenue", refused: "Non retenue" };

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Une erreur est survenue. Réessayez.");
}

function dossierParam(): string | null {
  return typeof window === "undefined" ? null : new URLSearchParams(window.location.search).get("dossier");
}

function urlWith(id: string | null): string {
  const url = new URL(window.location.href);
  if (id) url.searchParams.set("dossier", id); else url.searchParams.delete("dossier");
  return url.pathname + url.search + url.hash;
}

export default function PreregistrationReviews() {
  const session = useSession();
  const canDecide = WRITE_ROLES.includes(session?.user.role ?? "");
  const [status, setStatus] = useState("open");
  const [sort, setSort] = useState<Sort>("oldest");
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<PreregistrationReviewItem[]>([]);
  const [total, setTotal] = useState(0);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await preregistrationReviewApi.list({ status: status || undefined, q: query || undefined, page, size: SIZE, sort });
      setItems(result.items);
      setTotal(result.total);
      setError(null);
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setLoading(false);
    }
  }, [status, query, page, sort]);

  // Effectifs de chaque filtre, pour voir d'un coup d'œil ce qui attend.
  const loadCounts = useCallback(async () => {
    const counted = FILTERS.filter((filter) => filter.counted);
    const results = await Promise.allSettled(counted.map((filter) => preregistrationReviewApi.list({ status: filter.value, size: 1 })));
    const next: Record<string, number> = {};
    results.forEach((result, index) => { if (result.status === "fulfilled" && result.value) next[counted[index].value] = result.value.total; });
    setCounts(next);
  }, []);

  useEffect(() => {
    void load();
    const refresh = () => { if (document.visibilityState === "visible") { void load(); void loadCounts(); } };
    document.addEventListener("visibilitychange", refresh);
    return () => document.removeEventListener("visibilitychange", refresh);
  }, [load, loadCounts]);

  useEffect(() => { void loadCounts(); }, [loadCounts]);

  // Recherche 300 ms après la dernière frappe.
  useEffect(() => {
    const timer = window.setTimeout(() => { setQuery(text.trim()); setPage(1); }, 300);
    return () => window.clearTimeout(timer);
  }, [text]);

  // Chaque dossier a son adresse (?dossier=…) : lien partageable, bouton Retour du navigateur.
  useEffect(() => {
    const sync = () => setOpenId(dossierParam());
    sync();
    window.addEventListener("popstate", sync);
    return () => window.removeEventListener("popstate", sync);
  }, []);

  function open(id: string) {
    if (dossierParam()) window.history.replaceState({ dossier: id }, "", urlWith(id));
    else window.history.pushState({ dossier: id }, "", urlWith(id));
    setOpenId(id);
  }

  function close() {
    window.history.replaceState(null, "", urlWith(null));
    setOpenId(null);
  }

  const index = openId ? items.findIndex((item) => item.id === openId) : -1;
  const neighbours = {
    previous: index > 0 ? items[index - 1].id : null,
    next: index >= 0 && index < items.length - 1 ? items[index + 1].id : null,
    position: index >= 0 ? `${(page - 1) * SIZE + index + 1} / ${total}` : null,
  };

  return (
    <section className="prereg-reviews">
      <BackLink />
      <header className="page-intro">
        <h1>Préinscriptions</h1>
        <p>
          Les demandes envoyées par les candidats. Ouvrez un dossier pour voir les pièces et rendre votre
          décision : le candidat la lit dans son espace.
        </p>
      </header>

      <div className="filters">
        <input className="search" type="search" placeholder="Candidat, e-mail ou formation"
               aria-label="Rechercher une demande" value={text} onChange={(event) => setText(event.target.value)} />
        <select aria-label="État des demandes" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }}>
          {FILTERS.map((filter) => (
            <option key={filter.value} value={filter.value}>
              {filter.label}{counts[filter.value] !== undefined ? ` (${counts[filter.value]})` : ""}
            </option>
          ))}
        </select>
        <select aria-label="Ordre des demandes" value={sort} onChange={(event) => { setSort(event.target.value as Sort); setPage(1); }}>
          {SORTS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
        </select>
      </div>

      {error && <ErrorBanner error={error} onRetry={() => void load()} />}

      {loading && items.length === 0 ? (
        <p className="muted loading-status" role="status">Chargement des demandes…</p>
      ) : items.length === 0 ? (
        <p className="card empty">
          {query ? `Aucune demande ne correspond à « ${query} ».` : status === "open" ? "Aucune demande en attente : tout est à jour." : "Aucune demande dans cet état."}
        </p>
      ) : (
        <>
          <div className="table-wrap">
            <table className="table table-stack review-table">
              <thead>
                <tr><th>Candidat</th><th>Formation</th><th>Envoyée le</th><th>État</th><th><span className="sr-only">Action</span></th></tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td data-label="Candidat">
                      <strong>{item.candidate_name}</strong>
                      <div className="muted small">{item.candidate_email}</div>
                    </td>
                    <td data-label="Formation">
                      <div className="cell-stack">
                        <span>{item.program_name}</span>
                        <span className="muted small">
                          {item.specialty_name ?? "Tronc commun"} · {item.academic_year}
                          {session?.user.role === "admin" || session?.user.role === "direction" ? ` · ${item.institution_code}` : ""}
                        </span>
                      </div>
                    </td>
                    <td data-label="Envoyée le">{formatDay(item.created_at)}</td>
                    <td data-label="État">
                      <span className={`status-pill status-pill-${preregStatusTone(item.status)}`}>{preregStatusLabel(item.status)}</span>
                    </td>
                    <td className="actions">
                      <a className="btn btn-light btn-sm" href={`?dossier=${item.id}`}
                         onClick={(event) => {
                           if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
                           event.preventDefault();
                           open(item.id);
                         }}>
                        Ouvrir le dossier
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} size={SIZE} total={total} onChange={setPage} />
        </>
      )}

      {openId && (
        <ReviewDossier key={openId} id={openId} canDecide={canDecide} onClose={close}
                       neighbours={neighbours} onNavigate={open}
                       onDecided={() => { void load(); void loadCounts(); }} />
      )}
    </section>
  );
}

function Countdown({ until, onExpire }: { until: string; onExpire: () => void }) {
  const [now, setNow] = useState(() => Date.now());
  const expired = useRef(false);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const left = Math.max(0, new Date(until).getTime() - now);
  useEffect(() => {
    if (left === 0 && !expired.current) { expired.current = true; onExpire(); }
  }, [left, onExpire]);
  const minutes = Math.floor(left / 60000);
  const seconds = Math.floor((left % 60000) / 1000).toString().padStart(2, "0");
  return <>{minutes}:{seconds}</>;
}

function ReviewDossier({ id, canDecide, onClose, onDecided, neighbours, onNavigate }: {
  id: string; canDecide: boolean; onClose: () => void; onDecided: () => void;
  neighbours: { previous: string | null; next: string | null; position: string | null };
  onNavigate: (id: string) => void;
}) {
  const [dossier, setDossier] = useState<PreregistrationReview | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [decision, setDecision] = useState<PreregistrationDecisionStatus | null>(null);
  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState(false);
  const [acknowledged, setAcknowledged] = useState(false);
  const [ackError, setAckError] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let active = true;
    preregistrationReviewApi.get(id)
      .then((value) => { if (active) setDossier(value); })
      .catch((caught) => { if (active) setError(toApiError(caught)); });
    return () => { active = false; };
  }, [id]);

  // j / k : dossier suivant / précédent, hors saisie de texte.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      if (event.key === "j" && neighbours.next) onNavigate(neighbours.next);
      if (event.key === "k" && neighbours.previous) onNavigate(neighbours.previous);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [neighbours.next, neighbours.previous, onNavigate]);

  async function download(documentId: string, filename: string) {
    try {
      const blob = await preregistrationReviewApi.download(id, documentId);
      const url = URL.createObjectURL(blob);
      const link = window.document.createElement("a");
      link.href = url;
      link.download = filename;
      window.document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (caught) {
      setError(toApiError(caught));
    }
  }

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  const transcripts = dossier?.documents.filter((document) => document.doc_type === "transcript") ?? [];
  const completed = dossier?.interviews.find((interview) => interview.status === "completed") ?? null;
  const upcoming = dossier?.interviews.find((interview) => interview.status === "proposed" || interview.status === "confirmed") ?? null;
  const missing = [
    ...(transcripts.length === 0 ? ["sans relevé de notes"] : []),
    ...(completed ? [] : ["sans entretien passé"]),
  ];

  async function decide() {
    if (!decision) return;
    const rule = DECISIONS.find((item) => item.status === decision)!;
    if (rule.needsComment && !comment.trim()) {
      setCommentError(true);
      document.getElementById("review-comment")?.focus();
      return;
    }
    const needsAck = decision === "accepted" && missing.length > 0;
    if (needsAck && !acknowledged) {
      setAckError(true);
      document.getElementById("review-ack")?.focus();
      return;
    }
    setSaving(true);
    try {
      setDossier(await preregistrationReviewApi.decide(id, decision, comment, needsAck));
      setNotice(`Décision enregistrée : ${rule.label.toLowerCase()}.`);
      setDecision(null);
      setComment("");
      setAcknowledged(false);
      onDecided();
    } catch (caught) {
      const error = toApiError(caught);
      setError(error);
      notifyError(error);
    } finally {
      setSaving(false);
    }
  }

  async function undo() {
    setSaving(true);
    try {
      setDossier(await preregistrationReviewApi.undo(id));
      setNotice("Décision annulée : le dossier est revenu à l'étape précédente.");
      onDecided();
    } catch (caught) {
      const error = toApiError(caught);
      setError(error);
      notifyError(error);
    } finally {
      setSaving(false);
    }
  }

  function updateReport(report: EquivalenceReport) {
    setDossier((current) => current && {
      ...current,
      equivalence_reports: current.equivalence_reports.map((item) => item.id === report.id ? report : item),
    });
  }

  const options = dossier ? DECISIONS.filter((item) => item.from.includes(dossier.status)) : [];
  const steps = options.filter((option) => !option.final);
  const finals = options.filter((option) => option.final);
  const rule = decision ? DECISIONS.find((item) => item.status === decision) : null;

  return (
    <Modal title={dossier ? `Dossier de ${dossier.candidate_name}` : "Dossier du candidat"} onClose={onClose} wide closeOnBackdrop={!decision}>
      <nav className="review-nav" aria-label="Dossiers de la file">
        <button className="btn btn-light btn-sm" type="button" disabled={!neighbours.previous}
                onClick={() => neighbours.previous && onNavigate(neighbours.previous)}>
          Précédent
        </button>
        {neighbours.position && <span className="muted small">{neighbours.position}</span>}
        <button className="btn btn-light btn-sm" type="button" disabled={!neighbours.next}
                onClick={() => neighbours.next && onNavigate(neighbours.next)}>
          Suivant
        </button>
        <span className="review-nav-hint muted small"><kbd>J</kbd> suivant · <kbd>K</kbd> précédent</span>
        <button className="link-button small review-copy" type="button" onClick={() => void copyLink()}>
          {copied ? "Lien copié" : "Copier le lien du dossier"}
        </button>
      </nav>
      {error && <ErrorBanner error={error} />}
      {!dossier && !error && <p className="muted loading-status" role="status">Chargement du dossier…</p>}
      {dossier && (
        <div className="dossier-view review-dossier">
          <div className="review-dossier-head">
            <span className={`status-pill status-pill-${preregStatusTone(dossier.status)}`}>{preregStatusLabel(dossier.status)}</span>
            {dossier.decision_comment && (
              <p className="muted small">
                Dernier message{dossier.decided_by_name ? ` de ${dossier.decided_by_name}` : ""} : « {dossier.decision_comment} »
              </p>
            )}
          </div>

          {(notice || dossier.undo_until) && (
            <div className="banner banner-ok review-undo" role="status">
              <span>{notice ?? "Vous venez de rendre cette décision."}</span>
              {dossier.undo_until && (
                <button className="btn btn-light btn-sm" type="button" disabled={saving} onClick={() => void undo()}>
                  Annuler la décision (<Countdown until={dossier.undo_until}
                    onExpire={() => setDossier((current) => current && { ...current, undo_until: null })} />)
                </button>
              )}
            </div>
          )}

          <section className="evidence" aria-label="Avant de décider">
            <h3>Avant de décider</h3>
            <ul className="evidence-list">
              <li>
                <span className="evidence-label">Relevé de notes</span>
                <span className={`status-pill status-pill-${transcripts.length ? "ok" : "bad"}`}>
                  {transcripts.length ? `${transcripts.length} déposé${transcripts.length > 1 ? "s" : ""}` : "Aucun relevé"}
                </span>
              </li>
              <li>
                <span className="evidence-label">Entretien</span>
                {completed ? (
                  <span className={`status-pill status-pill-${ASSESSMENT[completed.assessment ?? ""]?.tone ?? "info"}`}>
                    {ASSESSMENT[completed.assessment ?? ""]?.label ?? "Passé, sans avis"}
                  </span>
                ) : upcoming ? (
                  <span className="status-pill status-pill-warn">Prévu le {formatSlot(upcoming.starts_at)}</span>
                ) : (
                  <span className="status-pill status-pill-bad">Pas d&apos;entretien</span>
                )}
              </li>
              <li>
                <span className="evidence-label">Pré-analyse</span>
                <span className={`status-pill status-pill-${dossier.equivalence_reports.length ? "info" : "neutral"}`}>
                  {dossier.equivalence_reports.length
                    ? `${dossier.equivalence_reports.length} jointe${dossier.equivalence_reports.length > 1 ? "s" : ""}`
                    : "Aucune (facultatif)"}
                </span>
              </li>
            </ul>
            {completed?.assessment_comment && (
              <p className="evidence-quote">
                « {completed.assessment_comment} »
                <span className="muted small"> · {completed.interviewer_name ?? "Chargé d'entretiens"}</span>
              </p>
            )}
          </section>

          <dl className="prereg-review">
            <div><dt>Formation</dt><dd>{dossier.program_name} · {dossier.specialty_name ?? "Tronc commun"}</dd></div>
            <div><dt>Rentrée</dt><dd>{dossier.academic_year}</dd></div>
            <div><dt>E-mail</dt><dd><a href={`mailto:${dossier.candidate_email}`}>{dossier.candidate_email}</a></dd></div>
            <div><dt>Téléphone</dt><dd><a href={`tel:${dossier.phone.replace(/\s/g, "")}`}>{formatPhone(dossier.phone)}</a></dd></div>
            <div><dt>Niveau actuel</dt><dd>{dossier.school_level}</dd></div>
            {dossier.declared_average != null && <div><dt>Moyenne déclarée</dt><dd>{formatGrade(dossier.declared_average)} / 20</dd></div>}
          </dl>

          <h3>Documents</h3>
          {dossier.documents.length === 0 ? <p className="muted small">Aucun document déposé.</p> : (
            <ul className="review-list">
              {dossier.documents.map((document) => (
                <li key={document.id}>
                  <span>{document.original_filename}<span className="muted small"> · {DOC_TYPES[document.doc_type] ?? document.doc_type} · {formatDay(document.created_at)}</span></span>
                  <button className="btn btn-light btn-sm action-download" type="button" onClick={() => void download(document.id, document.original_filename)}>
                    Télécharger
                  </button>
                </li>
              ))}
            </ul>
          )}

          {dossier.interviews.length > 0 && (
            <>
              <h3>Entretiens</h3>
              <ul className="review-list">
                {dossier.interviews.map((interview) => (
                  <li key={interview.id} className="review-list-block">
                    <span>
                      {formatSlot(interview.starts_at)}
                      <span className="muted small">
                        {` · ${INTERVIEW_STATUS[interview.status] ?? interview.status}`}
                        {interview.interviewer_name ? ` · ${interview.interviewer_name}` : ""}
                        {interview.cancellation_reason ? ` · ${interview.cancellation_reason}` : ""}
                      </span>
                    </span>
                    {interview.assessment && (
                      <span className={`status-pill status-pill-${ASSESSMENT[interview.assessment].tone}`}>{ASSESSMENT[interview.assessment].label}</span>
                    )}
                    {interview.assessment_comment && <p className="small review-note">« {interview.assessment_comment} »</p>}
                  </li>
                ))}
              </ul>
            </>
          )}

          {dossier.equivalence_reports.length > 0 && (
            <>
              <h3>Pré-analyses jointes</h3>
              <div className="review-reports">
                {dossier.equivalence_reports.map((report) => (
                  <ReportInline key={report.id} report={report} canDecide={canDecide} onUpdated={updateReport} onError={setError} />
                ))}
              </div>
            </>
          )}

          <h3>Historique</h3>
          <ol className="review-history">
            {dossier.history.map((entry, index) => (
              <li key={`${entry.changed_at}-${index}`}>
                <strong>{preregStatusLabel(entry.to_status)}</strong>
                <span className="muted small"> · {formatDay(entry.changed_at)}{entry.changed_by_name ? ` · ${entry.changed_by_name}` : ""}</span>
              </li>
            ))}
          </ol>

          {canDecide && options.length > 0 && (
            <section className="review-decision" aria-label="Décision">
              <h3>Décision</h3>
              <div className="decision-groups">
                {steps.length > 0 && (
                  <div className="decision-group" role="group" aria-labelledby="decision-steps">
                    <p id="decision-steps" className="decision-group-title">Faire avancer le dossier</p>
                    <div className="decision-buttons">
                      {steps.map((option) => (
                        <button key={option.status} type="button" className={option.tone} aria-pressed={decision === option.status}
                                onClick={() => { setDecision(option.status); setCommentError(false); }}>
                          {option.label}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                <div className="decision-group decision-group-final" role="group" aria-labelledby="decision-final">
                  <p id="decision-final" className="decision-group-title">Décision finale</p>
                  <div className="decision-buttons">
                    {finals.map((option) => (
                      <button key={option.status} type="button" className={option.tone} aria-pressed={decision === option.status}
                              onClick={() => { setDecision(option.status); setCommentError(false); setAckError(false); }}>
                        {option.label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
              {decision && rule && (
                <div className="decision-form">
                  {decision === "accepted" && missing.length > 0 && (
                    <div className={`decision-warning${ackError ? " is-error" : ""}`}>
                      <p>Ce dossier est incomplet : {missing.join(" et ")}.</p>
                      <label className="check">
                        <input id="review-ack" type="checkbox" checked={acknowledged}
                               aria-invalid={ackError || undefined}
                               onChange={(event) => { setAcknowledged(event.target.checked); setAckError(false); }} />
                        J&apos;accepte ce candidat {missing.join(" et ")} ; ce choix est enregistré au journal.
                      </label>
                    </div>
                  )}
                  <div className="field">
                    <label htmlFor="review-comment">Message au candidat{rule.needsComment ? " *" : " (facultatif)"}</label>
                    <textarea id="review-comment" rows={3} maxLength={2000} value={comment}
                              aria-invalid={commentError || undefined}
                              aria-describedby="review-comment-hint"
                              onChange={(event) => { setComment(event.target.value); setCommentError(false); }} />
                    <span id="review-comment-hint" className={commentError ? "field-error" : "hint"}>
                      {commentError
                        ? (decision === "rejected" ? "Expliquez le refus : le candidat lira ce message." : "Précisez la pièce ou l'information attendue.")
                        : rule.final
                          ? "Le candidat lit ce message dans son espace. Vous pourrez annuler pendant 10 minutes."
                          : "Le candidat lit ce message dans son espace."}
                    </span>
                  </div>
                  <div className="modal-actions">
                    <button className="btn btn-light" type="button" onClick={() => { setDecision(null); setAckError(false); }}>Annuler</button>
                    <button className={decision === "rejected" ? "btn btn-danger" : decision === "accepted" ? "btn btn-ok" : "btn"}
                            type="button" disabled={saving} onClick={() => void decide()}>
                      {saving ? "Enregistrement…" : `Confirmer : ${rule.label.toLowerCase()}`}
                    </button>
                  </div>
                </div>
              )}
            </section>
          )}
        </div>
      )}
    </Modal>
  );
}

/** Une pré-analyse jointe, lisible et décidable sans quitter le dossier. */
function ReportInline({ report, canDecide, onUpdated, onError }: {
  report: EquivalenceReport; canDecide: boolean;
  onUpdated: (report: EquivalenceReport) => void; onError: (error: ApiError) => void;
}) {
  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState(false);
  const [saving, setSaving] = useState(false);
  const [pending, setPending] = useState<"validated" | "refused" | null>(null);
  const fieldId = `report-comment-${report.id}`;

  /** Premier clic : on demande confirmation, comme pour la décision du dossier. */
  function ask(status: "validated" | "refused") {
    if (status === "refused" && !comment.trim()) {
      setCommentError(true);
      document.getElementById(fieldId)?.focus();
      return;
    }
    setPending(status);
  }

  async function run(action: () => Promise<EquivalenceReport>) {
    setSaving(true);
    try {
      onUpdated(await action());
    } catch (caught) {
      onError(toApiError(caught));
    } finally {
      setSaving(false);
      setPending(null);
    }
  }

  return (
    <details className="review-report">
      <summary>
        <span>{report.program_name}</span>
        <span className="muted small">
          {report.matched_subjects_count} matière{report.matched_subjects_count > 1 ? "s" : ""} sur {report.official_subjects_count} retrouvée{report.matched_subjects_count > 1 ? "s" : ""}
          {report.indicator_percent != null ? ` · ${Math.round(report.indicator_percent)} %` : ""}
        </span>
        <span className={`status-pill status-pill-${report.status === "validated" ? "ok" : report.status === "refused" ? "bad" : "warn"}`}>
          {REPORT_STATUS[report.status] ?? report.status}
        </span>
      </summary>
      <div className="review-report-body">
        <div>
          <h4>Correspondances</h4>
          {report.matched_subjects.length === 0 ? <p className="muted small">Aucune.</p> : (
            <ul className="small">
              {report.matched_subjects.map((match) => (
                <li key={`${match.official_subject_code}-${match.candidate_subject_name}`}>
                  {match.candidate_subject_name} → {match.official_subject_name}
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h4>Matières manquantes</h4>
          {report.missing_subjects.length === 0 ? <p className="muted small">Aucune.</p> : (
            <ul className="small">
              {report.missing_subjects.map((subject) => <li key={subject.code}>{subject.name}</li>)}
            </ul>
          )}
        </div>
      </div>
      {report.status === "to_review" && canDecide ? (
        <div className="review-report-decision">
          <div className="field">
            <label htmlFor={fieldId}>Commentaire (obligatoire si vous ne la retenez pas)</label>
            <textarea id={fieldId} rows={2} maxLength={2000} value={comment} aria-invalid={commentError || undefined}
                      onChange={(event) => { setComment(event.target.value); setCommentError(false); }} />
            {commentError && <span className="field-error">Expliquez pourquoi elle n&apos;est pas retenue : le candidat lira ce commentaire.</span>}
          </div>
          {pending ? (
            <div className="review-report-confirm" role="group" aria-label="Confirmer">
              <p className="small">
                {pending === "validated" ? "Retenir cette pré-analyse comme référence ?" : "Ne pas retenir cette pré-analyse ?"}
                {" "}Le candidat verra votre choix ; vous pourrez rouvrir la pré-analyse ensuite.
              </p>
              <div className="decision-buttons">
                <button className="btn btn-light btn-sm" type="button" onClick={() => setPending(null)}>Revenir</button>
                <button className={`btn btn-sm ${pending === "validated" ? "btn-ok" : "btn-danger"}`} type="button" disabled={saving}
                        onClick={() => void run(() => candidateEquivalenceApi.decide(report.id, pending, comment))}>
                  {saving ? "Enregistrement…" : pending === "validated" ? "Confirmer : retenir" : "Confirmer : ne pas retenir"}
                </button>
              </div>
            </div>
          ) : (
            <div className="decision-buttons">
              <button className="btn btn-ok btn-sm" type="button" disabled={saving} onClick={() => ask("validated")}>Retenir</button>
              <button className="btn btn-secondary btn-sm" type="button" disabled={saving} onClick={() => ask("refused")}>Ne pas retenir</button>
            </div>
          )}
        </div>
      ) : (
        <div className="review-report-decided">
          {report.decision_comment && <p className="muted small">Commentaire : {report.decision_comment}</p>}
          {canDecide && report.status !== "to_review" && (
            <button className="link-button small" type="button" disabled={saving}
                    onClick={() => void run(() => candidateEquivalenceApi.reopen(report.id))}>
              {saving ? "Réouverture…" : "Rouvrir pour changer d'avis"}
            </button>
          )}
        </div>
      )}
    </details>
  );
}
