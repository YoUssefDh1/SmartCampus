"use client";
// Espace responsable > Catalogue : formations & programmes (SA-20) et tarifs / admission (SA-21).
// Réservé aux comptes du personnel : le rôle vient de la session connectée, jamais d'un choix local.
import RequireAccount from "@/components/auth/RequireAccount";
import BackLink from "@/components/manager/BackLink";
import { useCallback, useEffect, useState } from "react";
import AdmissionManager from "@/components/catalog/AdmissionManager";
import CurriculaManager from "@/components/catalog/CurriculaManager";
import PaymentPlansManager from "@/components/catalog/PaymentPlansManager";
import ProgramsManager from "@/components/catalog/ProgramsManager";
import { CatalogContext, type CatalogCtx } from "@/components/catalog/shared";
import SubjectsManager from "@/components/catalog/SubjectsManager";
import TuitionManager from "@/components/catalog/TuitionManager";
import ErrorBanner from "@/components/ErrorBanner";
import { ApiError } from "@/lib/api/errors";
import { catalogApi } from "@/lib/api/services";
import { useSession } from "@/lib/auth/useSession";
import FeedbackHost from "@/components/ui/Feedback";
import Banner from "@/components/ui/Banner";
import type { Institution, Program } from "@/types/api";
import { MANAGER_ROLES } from "@/lib/auth/roles";

// Deux listes générales (formations, matières), puis ce qui se règle pour chaque formation.
const TABS = [
  { id: "programs", label: "Formations", Component: ProgramsManager, group: "main" },
  { id: "subjects", label: "Matières", Component: SubjectsManager, group: "main" },
  { id: "curricula", label: "Programmes", Component: CurriculaManager, group: "program" },
  { id: "admission", label: "Conditions", Component: AdmissionManager, group: "program" },
  { id: "tuition", label: "Frais", Component: TuitionManager, group: "program" },
  { id: "payment", label: "Paiement", Component: PaymentPlansManager, group: "program" },
] as const;

const WRITE_ROLES = ["admin", ...MANAGER_ROLES];
const READ_ROLES = [...WRITE_ROLES, "direction"];

export default function CatalogAdminPage() {
  return (
    <RequireAccount roles={READ_ROLES}>
      <CatalogAdmin />
    </RequireAccount>
  );
}

function CatalogAdmin() {
  const role = useSession()?.user.role ?? "";
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("programs");
  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [error, setError] = useState<ApiError | null>(null);
  const [focusProgramId, setFocusProgramId] = useState("");

  useEffect(() => {
    const syncTab = () => {
      const hash = window.location.hash.slice(1);
      if (TABS.some((t) => t.id === hash)) setTab(hash as (typeof TABS)[number]["id"]);
    };
    syncTab();
    window.addEventListener("hashchange", syncTab);
    return () => window.removeEventListener("hashchange", syncTab);
  }, []);

  const reloadPrograms = useCallback(() => {
    catalogApi.programs.list({ size: 100, sort: "name" })
      .then((p) => { setPrograms(p.items); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e : new ApiError(0, "UNKNOWN", String(e))));
  }, []);

  useEffect(() => {
    if (!role) return;
    catalogApi.institutions().then(setInstitutions).catch(() => setInstitutions([]));
    reloadPrograms();
  }, [role, reloadPrograms]);

  const ctx: CatalogCtx = {
    role, canWrite: WRITE_ROLES.includes(role), isAdmin: ["admin", "direction"].includes(role),
    institutions, programs, reloadPrograms, focusProgramId,
    openProgramSection: (programId, section) => { setFocusProgramId(programId); selectTab(section); },
  };
  const Active = TABS.find((t) => t.id === tab)!.Component;

  function selectTab(id: (typeof TABS)[number]["id"], focus = false) {
    if (id === "programs" || id === "subjects") setFocusProgramId("");
    setTab(id);
    history.pushState(null, "", `#${id}`);
    if (focus) document.getElementById(`tab-${id}`)?.focus();
  }

  // Flèches gauche / droite, Début et Fin : navigation au clavier entre les onglets.
  function onTabKey(event: React.KeyboardEvent) {
    const index = TABS.findIndex((t) => t.id === tab);
    const target = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: TABS.length - 1 }[event.key];
    if (target === undefined) return;
    event.preventDefault();
    selectTab(TABS[(target + TABS.length) % TABS.length].id, true);
  }

  return (
    <CatalogContext.Provider value={ctx}>
      <BackLink />
      <div className="spread" style={{ marginTop: 8 }}>
        <div>
          <h1>Catalogue des formations</h1>
          <p className="muted" style={{ margin: 0 }}>
            Formations, programmes, matières, conditions d&apos;admission, tarifs et modalités de paiement.
            Seules les informations <strong>publiées et valides</strong> sont vues par les candidats et l&apos;assistant.
          </p>
        </div>
      </div>

      {!ctx.canWrite && <Banner>Consultation seule : votre rôle ne permet pas de modifier le catalogue.</Banner>}
      {error && <ErrorBanner error={error} onRetry={reloadPrograms} />}

      <label className="field tabs-select">
        Section
        <select value={tab} onChange={(event) => selectTab(event.target.value as (typeof TABS)[number]["id"])}>
          {TABS.map((t) => <option key={t.id} value={t.id}>{t.group === "program" ? `Par formation · ${t.label}` : t.label}</option>)}
        </select>
      </label>
      <div className="tabs" role="tablist" aria-label="Sections du catalogue" onKeyDown={onTabKey}>
        {TABS.map((t, index) => (
          <span key={t.id} className="tab-slot">
            {index > 0 && TABS[index - 1].group !== t.group && (
              <span className="tabs-group-label" aria-hidden="true">Par formation :</span>
            )}
            <button id={`tab-${t.id}`} role="tab" aria-selected={tab === t.id} aria-controls="catalog-panel"
                    tabIndex={tab === t.id ? 0 : -1} className={`tab ${tab === t.id ? "tab-active" : ""}`}
                    onClick={() => selectTab(t.id)}>
              {t.label}
            </button>
          </span>
        ))}
      </div>
      {focusProgramId && tab !== "programs" && tab !== "subjects" && (
        <p className="catalog-focus">
          Formation : <strong>{programs.find((p) => p.id === focusProgramId)?.name ?? "sélectionnée"}</strong>
          {" · "}<button className="link-button" type="button" onClick={() => selectTab("programs")}>Retour aux formations</button>
        </p>
      )}
      {/* key : tout recharger quand le rôle change */}
      <div key={`${role}-${tab}-${focusProgramId}`} id="catalog-panel" role="tabpanel" aria-labelledby={`tab-${tab}`}><Active /></div>
      <FeedbackHost />
    </CatalogContext.Provider>
  );
}
