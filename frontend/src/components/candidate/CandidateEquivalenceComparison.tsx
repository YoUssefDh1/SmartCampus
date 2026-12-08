"use client";

import { useEffect, useRef, useState } from "react";
import { candidateDocumentsApi, candidateEquivalenceApi, candidatePreregistrationApi, programsApi } from "@/lib/api/services";
import { LIVE_STATUSES } from "@/lib/candidate/status";
import { notifyDossierChanged, openDossierStep } from "@/lib/candidate/dossierEvents";
import { formatDay } from "@/lib/dates";
import { ApiError } from "@/lib/api/errors";
import type { EquivalenceComparison, EquivalenceReport, EquivalenceReportStatus, Preregistration, Program, ProgramCurriculum } from "@/types/api";

type Result = EquivalenceReport | EquivalenceComparison;

function isSaved(result: Result): result is EquivalenceReport {
  return "id" in result && typeof (result as EquivalenceReport).id === "string";
}
import ErrorBanner from "@/components/ErrorBanner";

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

function formatNumber(value: number | null, suffix = ""): string {
  return value === null ? "Non renseigné" : `${new Intl.NumberFormat("fr-FR", {
    maximumFractionDigits: 1,
  }).format(value)}${suffix}`;
}

function curriculumLabel(curriculum: ProgramCurriculum["curricula"][number]): string {
  return [
    `Rentrée ${curriculum.academic_year}`,
    curriculum.specialty_name ?? "Tronc commun",
    ...(curriculum.version > 1 ? [`mise à jour ${curriculum.version}`] : []),
  ].join(" · ");
}

function plural(count: number, one: string, many: string): string {
  return `${count} ${count > 1 ? many : one}`;
}

function statusLabel(status: EquivalenceReportStatus): string {
  switch (status) {
    // Ce statut dit si le responsable s'appuie sur la pré-analyse, pas si la candidature est retenue.
    case "to_review": return "En attente de lecture";
    case "validated": return "Prise en compte";
    case "refused": return "Non retenue comme référence";
  }
}

export default function CandidateEquivalenceComparison() {
  const requestRef = useRef<Preregistration | null>(null);
  const requestProgramIdRef = useRef<string | null>(null);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [curricula, setCurricula] = useState<ProgramCurriculum["curricula"]>([]);
  const [programId, setProgramId] = useState("");
  const [curriculumId, setCurriculumId] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [sharing, setSharing] = useState(false);
  const [confirmingShare, setConfirmingShare] = useState(false);
  const [request, setRequest] = useState<Preregistration | null>(null);
  const [reports, setReports] = useState<EquivalenceReport[]>([]);
  const [loadingReports, setLoadingReports] = useState(true);
  const [loadingPrograms, setLoadingPrograms] = useState(true);
  const [loadingCurricula, setLoadingCurricula] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  // null : inconnu (on ne bloque pas) ; 0 : rien à comparer, on l'explique au lieu de griser le bouton.
  const [documentCount, setDocumentCount] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    candidateDocumentsApi.list(1, 1)
      .then((page) => { if (active) setDocumentCount(page.total); })
      .catch(() => {});
    // La pré-analyse porte sur les cycles ingénieurs : on le dit aux candidats d'une autre formation.
    candidatePreregistrationApi.listMine(1, 20)
      .then((page) => { if (active) setRequest(page.items.find((item) => LIVE_STATUSES.includes(item.status)) ?? null); })
      .catch(() => {});
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    async function loadReports() {
      try {
        const response = await candidateEquivalenceApi.listMine();
        if (active) setReports(response.items);
      } catch (caught) {
        if (active) setError(toApiError(caught));
      } finally {
        if (active) setLoadingReports(false);
      }
    }
    void loadReports();
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    async function loadPrograms() {
      setLoadingPrograms(true);
      setError(null);
      try {
        const firstPage = await programsApi.list({ cycle: "engineering", page: 1, size: 100 });
        const remainingPages = await Promise.all(
          Array.from({ length: Math.ceil(firstPage.total / firstPage.size) - 1 }, (_, index) =>
            programsApi.list({ cycle: "engineering", page: index + 2, size: firstPage.size }),
          ),
        );
        if (active) {
          const allPrograms = [...firstPage.items, ...remainingPages.flatMap((page) => page.items)];
          setPrograms(allPrograms);
          setProgramId((current) => current || allPrograms[0]?.id || "");
        }
      } catch (caught) {
        if (active) setError(toApiError(caught));
      } finally {
        if (active) setLoadingPrograms(false);
      }
    }
    void loadPrograms();
    return () => { active = false; };
  }, []);

  // La formation de la demande en cours est déjà connue : pas besoin de la choisir à nouveau.
  useEffect(() => {
    if (requestProgramIdRef.current) setProgramId(requestProgramIdRef.current);
  }, [programs.length, request?.program_id]);

  useEffect(() => {
    let active = true;
    if (!programId) {
      setCurricula([]);
      setCurriculumId("");
      return () => { active = false; };
    }

    async function loadCurricula() {
      setLoadingCurricula(true);
      setError(null);
      setResult(null);
      setCurricula([]);
      setCurriculumId("");
      try {
        const response = await programsApi.curriculum(programId);
        if (active) {
          setCurricula(response.curricula);
          // Le programme de la spécialité demandée, sinon le premier (le plus récent).
          const wanted = requestRef.current?.program_id === programId
            ? response.curricula.find((item) => item.specialty_name === requestRef.current?.specialty_name)
            : undefined;
          setCurriculumId((wanted ?? response.curricula[0])?.id ?? "");
        }
      } catch (caught) {
        if (active) setError(toApiError(caught));
      } finally {
        if (active) setLoadingCurricula(false);
      }
    }
    void loadCurricula();
    return () => { active = false; };
  }, [programId]);

  async function compare() {
    if (!programId || !curriculumId) return;
    setComparing(true);
    setError(null);
    setResult(null);
    try {
      // Auto-évaluation d'abord : rien n'est transmis tant que le candidat ne joint pas le rapport.
      setResult(await candidateEquivalenceApi.preview({ program_id: programId, curriculum_id: curriculumId }));
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setComparing(false);
    }
  }

  async function share() {
    if (!result || isSaved(result)) return;
    setSharing(true);
    setError(null);
    try {
      const report = await candidateEquivalenceApi.compare({
        program_id: result.program_id,
        curriculum_id: result.curriculum_id,
      });
      setResult(report);
      setReports((current) => [report, ...current.filter((item) => item.id !== report.id)]);
      notifyDossierChanged();
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setSharing(false);
    }
  }

  requestRef.current = request;
  const outsideScope = !!request && programs.length > 0 && !programs.some((program) => program.id === request.program_id);
  const requestProgramId = request && programs.some((program) => program.id === request.program_id) ? request.program_id : null;
  requestProgramIdRef.current = requestProgramId;

  return (
    <section className="candidate-equivalence">
      <div className="page-intro">
        <h2>Pré-analyse de vos matières</h2>
        <p>
          Facultatif, pour les candidats à un cycle ingénieur : comparez les matières de vos relevés au
          programme officiel. Le résultat reste privé tant que vous ne le joignez pas à votre dossier.
        </p>
      </div>

      {outsideScope && (
        <div className="card empty-action">
          <p>
            Votre demande porte sur <strong>{request?.program_name}</strong> : cette pré-analyse ne
            concerne que les cycles ingénieurs, vous pouvez passer cette étape.
          </p>
          <button className="btn btn-light btn-sm" type="button" onClick={() => openDossierStep("decision")}>
            Suivre ma demande
          </button>
        </div>
      )}

      {documentCount === 0 ? (
        <div className="card empty-action">
          <p>La pré-analyse lit les matières de vos relevés : déposez d&apos;abord un relevé de notes.</p>
          <button className="btn" type="button" onClick={() => openDossierStep("documents")}>
            Déposer un relevé
          </button>
        </div>
      ) : (
      <>
      {error && <ErrorBanner error={error} />}

      <form className="card candidate-equivalence-form" onSubmit={(event) => {
        event.preventDefault();
        void compare();
      }}>
        {requestProgramId && programId === requestProgramId ? (
          <div className="field">
            <span>Formation</span>
            <p className="field-static">
              <strong>{request?.program_name}</strong>
              <span className="muted small"> · celle de votre demande</span>
            </p>
            <button className="link-button small" type="button" onClick={() => setProgramId("")}>Comparer avec une autre formation</button>
          </div>
        ) : (
        <label className="field">
          Formation d’ingénieur
          <select
            value={programId}
            onChange={(event) => {
              setProgramId(event.target.value);
              setResult(null);
            }}
            disabled={loadingPrograms || programs.length === 0}
          >
            <option value="">
              {loadingPrograms ? "Chargement des formations…" : "Sélectionner une formation"}
            </option>
            {programs.map((program) => (
              <option key={program.id} value={program.id}>{program.name} · {program.school}</option>
            ))}
          </select>
        </label>
        )}
        {curricula.length === 1 ? (
          <div className="field">
            <span>Programme officiel</span>
            <p className="field-static">{curriculumLabel(curricula[0])}</p>
          </div>
        ) : (
        <label className="field">
          Programme officiel
          <select
            value={curriculumId}
            onChange={(event) => {
              setCurriculumId(event.target.value);
              setResult(null);
            }}
            disabled={loadingCurricula || curricula.length === 0}
          >
            <option value="">
              {loadingCurricula ? "Chargement des programmes…" : "Choisir la rentrée et la spécialité"}
            </option>
            {curricula.map((curriculum) => (
              <option key={curriculum.id} value={curriculum.id}>{curriculumLabel(curriculum)}</option>
            ))}
          </select>
        </label>
        )}
        {!loadingPrograms && programs.length === 0 && (
          <p className="candidate-equivalence-note" role="status">
            Aucune formation d’ingénieur active n’est disponible dans le catalogue.
          </p>
        )}
        {!loadingCurricula && programId && curricula.length === 0 && (
          <p className="candidate-equivalence-note" role="status">
            Aucun programme pédagogique actif n’est renseigné pour cette formation.
          </p>
        )}
        <button className="btn" type="submit" disabled={comparing || !programId || !curriculumId || documentCount === 0}>
          {comparing ? "Comparaison en cours…" : "Comparer mes matières"}
        </button>
      </form>

      {result && (
        <section className="card candidate-equivalence-result" aria-live="polite">
          <div className="candidate-equivalence-heading">
            <div>
              <h3>{result.program_name}</h3>
              <p className="muted small">
                {result.specialty_name ?? "Tronc commun"} · programme {result.academic_year}
              </p>
              {isSaved(result) ? (
                <p className="candidate-report-status" role="status">
                  Joint à votre dossier le {formatDay(result.created_at)} · {statusLabel(result.status)}
                </p>
              ) : (
                <p className="candidate-report-status" role="status">Résultat privé : non transmis à l&apos;établissement</p>
              )}
              {isSaved(result) && result.decided_by_name && (
                <p className="muted small">
                  Décision de {result.decided_by_name}
                  {result.decision_comment ? ` : ${result.decision_comment}` : ""}
                </p>
              )}
            </div>
          </div>
          <div className="equivalence-summary">
            <p className="equivalence-summary-lead">
              {result.matched_subjects_count} des {plural(result.official_subjects_count, "matière", "matières")} du programme
              {result.matched_subjects_count > 1 ? " se retrouvent" : " se retrouve"} dans vos relevés.
            </p>
            <p className="small">
              Ce n&apos;est pas une décision d&apos;admission : c&apos;est un repère pour préparer votre dossier et votre entretien.
              {" "}Taux de correspondance indicatif : {formatNumber(result.indicator_percent, " %")}.
            </p>
          </div>

          {result.warnings.map((warning) => (
            <p className="candidate-equivalence-note" role="status" key={warning}>{warning}</p>
          ))}

          <h4>Matières retrouvées</h4>
          {result.matched_subjects.length === 0 ? (
            <p className="muted small">Aucune matière de vos relevés ne correspond assez nettement au programme.</p>
          ) : (
            <div className="table-wrap">
              <table className="table table-stack">
                <thead>
                  <tr><th>Votre matière</th><th>Matière du programme</th><th>Ressemblance</th><th>Crédits</th><th>Heures</th></tr>
                </thead>
                <tbody>
                  {result.matched_subjects.map((match) => (
                    <tr key={`${match.official_subject_code}-${match.candidate_subject_name}`}>
                      <td data-label="Votre matière">{match.candidate_subject_name}</td>
                      <td data-label="Matière du programme">{match.official_subject_name}</td>
                      <td data-label="Ressemblance">{formatNumber(match.score_percent, " %")}</td>
                      <td data-label="Crédits">
                        {formatNumber(match.candidate_credits)} / {formatNumber(match.official_credits)}
                      </td>
                      <td data-label="Heures">
                        {formatNumber(match.candidate_hours, " h")} / {formatNumber(match.official_hours, " h")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <h4>Matières du programme non retrouvées</h4>
          {result.missing_subjects.length === 0 ? (
            <p className="muted small">Toutes les matières du programme se retrouvent dans vos relevés.</p>
          ) : (
            <ul className="candidate-equivalence-missing">
              {result.missing_subjects.map((subject) => (
                <li key={subject.code}>
                  <strong>{subject.name}</strong> ({subject.code})
                  {" · "}{formatNumber(subject.credits, " crédits")}
                  {" · "}{formatNumber(subject.hours, " h")}
                  {subject.is_mandatory ? " · obligatoire" : " · optionnelle"}
                </li>
              ))}
            </ul>
          )}

          {result.unmatched_candidate_subjects.length > 0 && (
            <>
              <h4>Vos matières sans équivalent dans le programme</h4>
              <p className="muted small">{result.unmatched_candidate_subjects.join(", ")}</p>
            </>
          )}
          {!isSaved(result) && (
            <div className="equivalence-share">
              <p className="small">
                Joint à votre dossier, ce résultat aide le responsable de la formation à préparer votre entretien.
                La décision reste la sienne.
              </p>
              {confirmingShare ? (
                <div className="equivalence-share-confirm" role="group" aria-label="Confirmer l'envoi">
                  <p className="small">
                    Le responsable de la formation verra ce résultat. Une fois joint, il reste dans votre dossier.
                  </p>
                  <div className="row">
                    <button className="btn btn-sm" type="button" disabled={sharing}
                            onClick={() => { setConfirmingShare(false); void share(); }}>
                      {sharing ? "Envoi…" : "Oui, joindre à mon dossier"}
                    </button>
                    <button className="btn btn-light btn-sm" type="button" onClick={() => setConfirmingShare(false)}>
                      Annuler
                    </button>
                  </div>
                </div>
              ) : (
                <button className="btn btn-sm" type="button" disabled={sharing} onClick={() => setConfirmingShare(true)}>
                  {sharing ? "Envoi…" : "Joindre à mon dossier"}
                </button>
              )}
            </div>
          )}
          <details className="candidate-equivalence-method">
            <summary>Comment ce résultat est calculé</summary>
            <p>{result.method}</p>
          </details>
        </section>
      )}

      </>
      )}

      {reports.length > 0 && (
      <section className="card candidate-report-history">
        <h3>Pré-analyses jointes à mon dossier</h3>
        {loadingReports ? (
          <p className="muted small loading-status" role="status">Chargement des pré-analyses…</p>
        ) : reports.length === 0 ? (
          <p className="muted small">Aucune pré-analyse jointe pour l&apos;instant.</p>
        ) : (
          <ul>
            {reports.map((report) => (
              <li key={report.id}>
                <span>
                  <strong>{report.program_name}</strong>
                  {" · "}{report.specialty_name ?? "Tronc commun"}
                  {" · "}{formatNumber(report.indicator_percent, " %")}
                  {" · "}{statusLabel(report.status)}
                  {" · "}{formatDay(report.created_at)}
                </span>
                <button className="btn btn-light btn-sm" type="button" onClick={() => setResult(report)}>
                  Consulter
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
      )}
    </section>
  );
}
