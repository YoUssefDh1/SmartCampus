"use client";

import { useEffect, useState } from "react";
import { candidateDocumentsApi, candidateEquivalenceApi, programsApi } from "@/lib/api/services";
import { notifyDossierChanged, openDossierStep } from "@/lib/candidate/dossierEvents";
import { formatDay } from "@/lib/dates";
import { ApiError } from "@/lib/api/errors";
import type { EquivalenceReport, EquivalenceReportStatus, Program, ProgramCurriculum } from "@/types/api";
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
    curriculum.specialty_name ?? "Tronc commun",
    curriculum.academic_year,
    ...(curriculum.version > 1 ? [`mise à jour ${curriculum.version}`] : []),
  ].join(" · ");
}

function statusLabel(status: EquivalenceReportStatus): string {
  switch (status) {
    case "to_review": return "À examiner";
    case "validated": return "Validé";
    case "refused": return "Refusé";
  }
}

export default function CandidateEquivalenceComparison() {
  const [programs, setPrograms] = useState<Program[]>([]);
  const [curricula, setCurricula] = useState<ProgramCurriculum["curricula"]>([]);
  const [programId, setProgramId] = useState("");
  const [curriculumId, setCurriculumId] = useState("");
  const [result, setResult] = useState<EquivalenceReport | null>(null);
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
          setCurriculumId(response.curricula[0]?.id ?? "");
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
      const report = await candidateEquivalenceApi.compare({
        program_id: programId,
        curriculum_id: curriculumId,
      });
      setResult(report);
      setReports((current) => [report, ...current.filter((item) => item.id !== report.id)]);
      notifyDossierChanged();
    } catch (caught) {
      setError(toApiError(caught));
    } finally {
      setComparing(false);
    }
  }

  return (
    <section className="candidate-equivalence">
      <div className="page-intro">
        <h2>Pré-analyse de vos matières</h2>
        <p>
          Facultatif. Comparez les matières de vos relevés au programme officiel d’un cycle ingénieur.
          Le taux est indicatif : la décision revient au responsable de la formation.
        </p>
      </div>

      {documentCount === 0 && (
        <div className="card empty-action">
          <p>
            La pré-analyse compare les matières lues dans vos relevés. Déposez d&apos;abord au moins un
            relevé de notes.
          </p>
          <button className="btn btn-light btn-sm" type="button" onClick={() => openDossierStep("documents")}>
            Déposer un relevé
          </button>
        </div>
      )}

      {error && <ErrorBanner error={error} />}

      <form className="card candidate-equivalence-form" onSubmit={(event) => {
        event.preventDefault();
        void compare();
      }}>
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
        <label className="field">
          Programme pédagogique officiel
          <select
            value={curriculumId}
            onChange={(event) => {
              setCurriculumId(event.target.value);
              setResult(null);
            }}
            disabled={loadingCurricula || curricula.length === 0}
          >
            <option value="">
              {loadingCurricula ? "Chargement des programmes…" : "Sélectionner une version"}
            </option>
            {curricula.map((curriculum) => (
              <option key={curriculum.id} value={curriculum.id}>{curriculumLabel(curriculum)}</option>
            ))}
          </select>
        </label>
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
              <p className="candidate-report-status" role="status">
                Rapport du {formatDay(result.created_at)} · {statusLabel(result.status)}
              </p>
              {result.decided_by_name && (
                <p className="muted small">
                  Décision de {result.decided_by_name}
                  {result.decision_comment ? ` : ${result.decision_comment}` : ""}
                </p>
              )}
            </div>
            <strong className="candidate-equivalence-score">{formatNumber(result.indicator_percent, " %")}</strong>
          </div>
          <progress
            className="candidate-equivalence-progress"
            aria-label="Taux indicatif de correspondance"
            max={100}
            value={result.indicator_percent}
          />
          <p className="muted small">
            {result.matched_subjects_count} matière(s) rapprochée(s) sur {result.official_subjects_count};
            {" "}{result.missing_subjects_count} matière(s) officielle(s) manquante(s).
          </p>

          {result.warnings.map((warning) => (
            <p className="candidate-equivalence-note" role="status" key={warning}>{warning}</p>
          ))}

          <h4>Correspondances proposées</h4>
          {result.matched_subjects.length === 0 ? (
            <p className="muted small">Aucune correspondance au-dessus du seuil indicatif.</p>
          ) : (
            <div className="table-wrap">
              <table className="table table-stack">
                <thead>
                  <tr><th>Matière du candidat</th><th>Matière officielle</th><th>Score</th><th>Crédits</th><th>Heures</th></tr>
                </thead>
                <tbody>
                  {result.matched_subjects.map((match) => (
                    <tr key={`${match.official_subject_code}-${match.candidate_subject_name}`}>
                      <td data-label="Matière du candidat">{match.candidate_subject_name}</td>
                      <td data-label="Matière officielle">{match.official_subject_name}</td>
                      <td data-label="Score">{formatNumber(match.score_percent, " %")}</td>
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

          <h4>Matières officielles manquantes</h4>
          {result.missing_subjects.length === 0 ? (
            <p className="muted small">Aucune matière officielle manquante selon le seuil indicatif.</p>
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
              <h4>Matières du candidat sans rapprochement</h4>
              <p className="muted small">{result.unmatched_candidate_subjects.join(", ")}</p>
            </>
          )}
          <details className="candidate-equivalence-method">
            <summary>Méthode de calcul et limites</summary>
            <p>{result.method}</p>
            <p>Dimensions disponibles : {result.dimensions_used.join(", ")}.</p>
          </details>
        </section>
      )}

      <section className="card candidate-report-history">
        <h3>Mes rapports enregistrés</h3>
        {loadingReports ? (
          <p className="muted small" role="status">Chargement des rapports…</p>
        ) : reports.length === 0 ? (
          <p className="muted small">
            Aucun rapport pour l&apos;instant. Chaque comparaison est enregistrée ici et transmise au
            responsable de la formation.
          </p>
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
    </section>
  );
}
