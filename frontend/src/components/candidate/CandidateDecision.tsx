"use client";
// Dernière étape du dossier : où en est la demande, le message de l'établissement, et la
// possibilité de retirer la demande tant qu'aucune décision finale n'est prise.
import { useCallback, useEffect, useState } from "react";
import ErrorBanner from "@/components/ErrorBanner";
import Modal from "@/components/ui/Modal";
import { ApiError } from "@/lib/api/errors";
import { candidatePreregistrationApi } from "@/lib/api/services";
import { notifyDossierChanged, openDossierStep } from "@/lib/candidate/dossierEvents";
import { FINAL_STATUSES, WITHDRAWABLE, preregStatusLabel, preregStatusTone, reviewDelayText } from "@/lib/candidate/status";
import RequestTimeline from "@/components/candidate/RequestTimeline";
import { formatDay } from "@/lib/dates";
import type { Preregistration } from "@/types/api";

const EXPLAIN: Record<string, string> = {
  submitted: "Votre demande est arrivée. Un responsable académique va l'étudier.",
  qcm_completed: "Votre demande est arrivée. Un responsable académique va l'étudier.",
  validated: "Votre dossier est recevable. L'entretien d'admission est la prochaine étape.",
  interview_scheduled: "Votre entretien est programmé. La décision viendra après l'entretien.",
  interviewed: "Votre entretien a eu lieu. L'établissement prend sa décision.",
  complement_required: "L'établissement a besoin d'une pièce ou d'une précision avant de continuer.",
  accepted: "Votre admission est acceptée. L'établissement vous contactera pour l'inscription.",
  enrolled: "Votre inscription est finalisée.",
  rejected: "Votre demande n'a pas été retenue. Vous pouvez en envoyer une autre pour une autre formation.",
  withdrawn: "Vous avez retiré cette demande.",
  abandoned: "Cette demande a été close faute de suite.",
};

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Une erreur est survenue. Réessayez.");
}

export default function CandidateDecision() {
  const [requests, setRequests] = useState<Preregistration[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [withdrawing, setWithdrawing] = useState<Preregistration | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setRequests((await candidatePreregistrationApi.listMine(1, 20)).items);
      setError(null);
    } catch (caught) {
      setError(toApiError(caught));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function withdraw() {
    if (!withdrawing) return;
    setBusy(true);
    try {
      await candidatePreregistrationApi.withdraw(withdrawing.id);
      setWithdrawing(null);
      notifyDossierChanged();
      await load();
    } catch (caught) {
      setError(toApiError(caught));
      setWithdrawing(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="candidate-decision">
      <div className="page-intro">
        <h2>Suivi de ma demande</h2>
        <p>La décision revient toujours à un responsable de l&apos;établissement, jamais à l&apos;assistant.</p>
      </div>
      {error && <ErrorBanner error={error} onRetry={() => void load()} />}
      {requests === null && !error && <p className="muted small loading-status" role="status">Chargement de vos demandes…</p>}
      {requests?.length === 0 && (
        <section className="card empty-action">
          <p>Aucune demande envoyée pour l&apos;instant.</p>
          <button className="btn" type="button" onClick={() => openDossierStep("preinscription")}>Remplir ma préinscription</button>
        </section>
      )}
      {requests?.map((request) => (
        <article key={request.id} className="card decision-card">
          <header className="decision-card-head">
            <div>
              <h3>{request.program_name}</h3>
              <p className="muted small">
                Rentrée {request.academic_year}
                {request.specialty_name ? ` · ${request.specialty_name}` : ""}
                {` · envoyée le ${formatDay(request.created_at)}`}
              </p>
            </div>
            <span className={`status-pill status-pill-${preregStatusTone(request.status)}`}>
              {preregStatusLabel(request.status)}
            </span>
          </header>
          {request.status === "accepted" || request.status === "enrolled" ? (
            <div className="decision-outcome decision-outcome-ok">
              <h4>Vous êtes admis{request.status === "enrolled" ? " et inscrit" : ""} en {request.program_name}</h4>
              {request.decision_comment && <p className="decision-outcome-message">« {request.decision_comment} »</p>}
              <ol className="decision-steps">
                <li>Surveillez votre boîte e-mail : l&apos;établissement vous écrit pour finaliser votre inscription.</li>
                <li>Gardez à portée de main les documents de votre dossier, ils pourront vous être redemandés.</li>
                <li>Une question ? Écrivez à l&apos;établissement (coordonnées en bas de page) ou demandez à l&apos;assistant.</li>
              </ol>
              <div className="decision-actions">
                <a className="btn btn-light" href={`/programs/${request.program_id}`}>Revoir la fiche de la formation</a>
              </div>
            </div>
          ) : request.status === "rejected" ? (
            <div className="decision-outcome decision-outcome-bad">
              <h4>Votre demande n&apos;a pas été retenue</h4>
              {request.decision_comment && (
                <blockquote className="decision-comment">
                  <span className="muted small">Motif indiqué par l&apos;établissement{request.decided_at ? `, le ${formatDay(request.decided_at)}` : ""}</span>
                  <p>{request.decision_comment}</p>
                </blockquote>
              )}
              <p>Vous pouvez envoyer une demande pour une autre formation : votre dossier et vos documents sont conservés.</p>
              <div className="decision-actions">
                <a className="btn" href="/programs">Voir les autres formations</a>
                <button className="btn btn-light" type="button" onClick={() => openDossierStep("preinscription")}>Nouvelle préinscription</button>
                <a className="btn btn-light" href="/chat">Demander conseil à l&apos;assistant</a>
              </div>
            </div>
          ) : (
            <>
              <p>{EXPLAIN[request.status] ?? ""}</p>
              {!FINAL_STATUSES.includes(request.status) && request.status !== "withdrawn" && request.status !== "abandoned" && (
                <>
                  <RequestTimeline status={request.status} />
                  <p className="muted small">{reviewDelayText()}</p>
                </>
              )}
              {request.decision_comment && (
                <blockquote className="decision-comment">
                  <span className="muted small">Message de l&apos;établissement{request.decided_at ? `, le ${formatDay(request.decided_at)}` : ""}</span>
                  <p>{request.decision_comment}</p>
                </blockquote>
              )}
            </>
          )}
          {(request.status === "complement_required" || WITHDRAWABLE.includes(request.status)) && (
            <div className="decision-actions">
              {request.status === "complement_required" && (
                <button className="btn" type="button" onClick={() => openDossierStep("documents")}>Ajouter un document</button>
              )}
              {WITHDRAWABLE.includes(request.status) && (
                <button className="btn btn-light" type="button" onClick={() => setWithdrawing(request)}>Retirer ma demande</button>
              )}
            </div>
          )}
        </article>
      ))}

      {withdrawing && (
        <Modal title="Retirer cette demande ?" onClose={() => setWithdrawing(null)}>
          <p>
            Votre préinscription en <strong>{withdrawing.program_name}</strong> sera retirée et un entretien
            éventuellement réservé sera annulé. Vous pourrez envoyer une nouvelle demande plus tard.
          </p>
          <div className="modal-actions">
            <button className="btn btn-light" type="button" onClick={() => setWithdrawing(null)}>Garder ma demande</button>
            <button className="btn btn-danger" type="button" disabled={busy} onClick={() => void withdraw()}>
              {busy ? "Retrait…" : "Retirer la demande"}
            </button>
          </div>
        </Modal>
      )}
    </section>
  );
}
