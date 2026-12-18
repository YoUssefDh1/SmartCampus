"use client";

import { useEffect, useState } from "react";
import BackLink from "@/components/manager/BackLink";
import ErrorBanner from "@/components/ErrorBanner";
import { ApiError } from "@/lib/api/errors";
import { agentConfigApi } from "@/lib/api/services";
import { useSession } from "@/lib/auth/useSession";
import { notify, notifyError } from "@/components/ui/Snackbar";
import { confirmAction, default as FeedbackHost } from "@/components/ui/Feedback";
import type { AgentConfig, AgentSettings, AgentSource, AgentToolKind } from "@/types/api";

function apiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, "UNKNOWN", error instanceof Error ? error.message : String(error));
}

function findSchoolSettings(config: AgentConfig, school: string | null): AgentSettings | null {
  if (!school) return null;
  return config.schools.find((item) =>
    item.school?.toUpperCase() === school.toUpperCase()
  ) ?? null;
}

export default function AgentConfigManager() {
  const session = useSession();
  const role = session?.user.role ?? "";
  const isAdmin = role === "admin";
  const isManager = role.endsWith("_manager");
  const canWrite = isAdmin || isManager;
  const school = isManager ? (session?.user.school_scope ?? null) : null;

  const [config, setConfig] = useState<AgentConfig | null>(null);
  const [sources, setSources] = useState<AgentSource[]>([]);
  const [settings, setSettings] = useState<AgentSettings | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!role) return;
    setLoading(true);
    Promise.all([agentConfigApi.get(), agentConfigApi.listSources(school ?? undefined)])
      .then(([nextConfig, nextSources]) => {
        setConfig(nextConfig);
        setSources(nextSources);
        setSettings(isManager
          ? findSchoolSettings(nextConfig, school)
          : nextConfig.global_settings);
        setError(null);
      })
      .catch((caught) => setError(apiError(caught)))
      .finally(() => setLoading(false));
  }, [role, isManager, school]);

  async function saveSettings() {
    if (!settings || !canWrite) return;
    setSaving(true);
    try {
      const next = isAdmin
        ? await agentConfigApi.updateGlobal({
            disabled_tools: settings.disabled_tools,
            knowledge_base_enabled: settings.knowledge_base_enabled,
            uploaded_documents_enabled: settings.uploaded_documents_enabled,
          })
        : school
          ? await agentConfigApi.updateSchool(school, {
              disabled_tools: settings.disabled_tools,
              knowledge_base_enabled: settings.knowledge_base_enabled,
              uploaded_documents_enabled: settings.uploaded_documents_enabled,
            })
          : null;
      if (next) {
        setConfig(next);
        setSettings(isManager ? findSchoolSettings(next, school) : next.global_settings);
      }
      setError(null);
      notify("Paramètres de l'agent enregistrés.");
    } catch (caught) {
      setError(apiError(caught));
      notifyError(caught);
    } finally {
      setSaving(false);
    }
  }

  async function toggleDocument(source: AgentSource, enabled: boolean) {
    if (!source.document_id || !canWrite) return;
    try {
      const updated = await agentConfigApi.setDocumentEnabled(source.document_id, enabled);
      setSources((current) => current.map((item) => item.document_id === updated.document_id ? updated : item));
      notify(enabled ? "Document autorisé pour l'agent." : "Document retiré des réponses de l'agent.");
    } catch (caught) {
      setError(apiError(caught));
      notifyError(caught);
    }
  }

  async function toggleTool(name: string, kind: AgentToolKind) {
    if (!settings) return;
    const disabling = !settings.disabled_tools.includes(name);
    if (kind === "action" && disabling) {
      const confirmed = await confirmAction({
        title: "Désactiver cette action ?",
        message: "L’agent ne pourra plus effectuer cette action. Voulez-vous continuer ?",
        confirmLabel: "Désactiver",
        danger: true,
      });
      if (!confirmed) return;
    }
    setSettings({
      ...settings,
      disabled_tools: !disabling
        ? settings.disabled_tools.filter((item) => item !== name)
        : [...settings.disabled_tools, name],
    });
  }

  if (loading) return <div className="card muted">Chargement de la configuration…</div>;

  return (
    <div className="stack">
      <BackLink />
      <div className="page-intro">
        <h1>Paramètres de l&apos;agent</h1>
        <p className="muted">Contrôlez les outils et les sources utilisables dans les réponses.</p>
      </div>
      {error && <ErrorBanner error={error} />}

      {settings && (
        <section className="card stack" aria-labelledby="agent-tools-title">
          <h2 id="agent-tools-title" className="card-title">
            {isAdmin ? "Règles globales" : `Règles de ${school ?? "votre école"}`}
          </h2>
          <label className="check">
            <input
              type="checkbox"
              checked={settings.knowledge_base_enabled}
              disabled={!canWrite}
              onChange={(event) => setSettings({ ...settings, knowledge_base_enabled: event.target.checked })}
            />
            Autoriser les fiches officielles du dossier
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={settings.uploaded_documents_enabled}
              disabled={!canWrite}
              onChange={(event) => setSettings({ ...settings, uploaded_documents_enabled: event.target.checked })}
            />
            Autoriser les documents téléversés
          </label>

          <h3>Outils</h3>
          {config?.tools.map((tool) => {
            const disabled = settings.disabled_tools.includes(tool.name);
            const globallyLocked = isManager && !tool.enabled;
            const unavailable = isManager && (!tool.school_scoped || globallyLocked);
            return (
              <label className="check agent-tool-check" key={tool.name}>
                <input
                  type="checkbox"
                  checked={isManager ? tool.enabled && !disabled : !disabled}
                  disabled={!canWrite || unavailable}
                  onChange={() => void toggleTool(tool.name, tool.kind)}
                />
                <span>
                  <strong>{tool.description}</strong>
                  {isManager && !tool.school_scoped && (
                    <small className="muted"> · réglage réservé à l&apos;administrateur</small>
                  )}
                  {globallyLocked && (
                    <small className="muted"> · désactivé globalement par l&apos;administrateur</small>
                  )}
                </span>
              </label>
            );
          })}
          {canWrite && (
            <div className="form-actions">
              <button className="btn" type="button" onClick={() => void saveSettings()} disabled={saving}>
                {saving ? "Enregistrement…" : "Enregistrer"}
              </button>
            </div>
          )}
        </section>
      )}

      <section className="stack" aria-labelledby="agent-sources-title">
        <h2 id="agent-sources-title">Sources consultables</h2>
        {sources.length === 0 ? (
          <div className="card muted">Aucune source disponible.</div>
        ) : sources.map((source) => (
          <article className="card stack" key={source.document_id ?? `${source.kind}-${source.file}`}>
            <div>
              <h3 className="card-title">{source.title}</h3>
              <p className="muted small">{source.file}</p>
              <p className="muted small">
                {source.kind === "document" ? "Document téléversé" : "Fiche officielle"}
                {source.school ? ` · ${source.school}` : ""}
                {source.program_code ? ` · ${source.program_code}` : ""}
                {` · ${source.passages} passage(s)`}
              </p>
            </div>
            <p className={source.allowed ? "muted" : "muted"}>
              {source.allowed ? "Autorisé pour l'agent" : source.reason ?? "Non autorisé"}
            </p>
            {source.kind === "document" && source.document_id && (
              <label className="check">
                <input
                  type="checkbox"
                  checked={Boolean(source.agent_enabled)}
                  disabled={!canWrite || source.document_status !== "active"}
                  onChange={(event) => void toggleDocument(source, event.target.checked)}
                />
                Inclure ce document dans les réponses
              </label>
            )}
          </article>
        ))}
      </section>
      <FeedbackHost />
    </div>
  );
}
