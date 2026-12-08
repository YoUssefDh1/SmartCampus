"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import RequireAccount from "@/components/auth/RequireAccount";
import { SchoolLogo } from "@/components/SchoolMark";
import AnimatedCount from "@/components/ui/AnimatedCount";
import { appointmentsApi, candidateEquivalenceApi, catalogApi, preregistrationReviewApi } from "@/lib/api/services";
import { roleLabel, toolsFor, type StaffTool } from "@/lib/auth/roles";
import { useSession } from "@/lib/auth/useSession";

const STAFF = ["admin", "iit_manager", "isb_manager", "direction", "interviewer", "advisor"];

export default function ManagerPage() {
  return (
    <RequireAccount roles={STAFF}>
      <ManagerHome />
    </RequireAccount>
  );
}

function plural(count: number, one: string, many: string) {
  return `${count} ${count > 1 ? many : one}`;
}

/** Ce qui attend le responsable dans chaque outil : la page répond à « qu'est-ce que j'ai à faire ? ». */
async function pendingFor(tool: StaffTool): Promise<{ text: string; urgent: boolean } | null> {
  if (tool.href === "/manager/preregistrations") {
    // Seul ce qui attend le responsable compte comme urgent : une demande en attente du candidat
    // (complément) ou d'un entretien à venir n'appelle aucune action de sa part.
    const [fresh, quiz, interviewed, open] = await Promise.all(
      ["submitted", "qcm_completed", "interviewed", "open"].map((status) =>
        preregistrationReviewApi.list({ status, size: 1 }).then((page) => page.total)),
    );
    const toStudy = fresh + quiz;
    const parts = [
      ...(toStudy ? [plural(toStudy, "nouvelle demande à étudier", "nouvelles demandes à étudier")] : []),
      ...(interviewed ? [plural(interviewed, "décision à prendre", "décisions à prendre")] : []),
    ];
    if (parts.length) return { text: parts.join(" · "), urgent: true };
    return open
      ? { text: `Rien à traiter · ${plural(open, "demande en cours", "demandes en cours")} chez les candidats ou en entretien`, urgent: false }
      : { text: "Aucune demande en cours", urgent: false };
  }
  if (tool.href === "/manager/equivalence-reports") {
    const page = await candidateEquivalenceApi.listForReview("to_review", 1, 1);
    return page.total
      ? { text: plural(page.total, "pré-analyse à examiner", "pré-analyses à examiner"), urgent: true }
      : { text: "Aucune pré-analyse en attente", urgent: false };
  }
  if (tool.href === "/manager/appointments") {
    const page = await appointmentsApi.listMine();
    const waiting = page.items.filter((item) => item.status === "proposed").length;
    return waiting
      ? { text: plural(waiting, "demande à confirmer", "demandes à confirmer"), urgent: true }
      : { text: "Aucune demande en attente", urgent: false };
  }
  if (tool.href === "/manager/catalog") {
    const page = await catalogApi.programs.list({ size: 1 });
    return { text: plural(page.total, "formation", "formations"), urgent: false };
  }
  return null;
}

function ManagerHome() {
  const session = useSession();
  const router = useRouter();
  const role = session?.user.role ?? "";
  const tools = toolsFor(role);

  const onlyTool = tools.length === 1 ? tools[0].href : null;
  // Un seul outil (chargé d'entretiens) : inutile de passer par un accueil à une carte.
  useEffect(() => {
    if (onlyTool) router.replace(onlyTool);
  }, [onlyTool, router]);
  const [pending, setPending] = useState<Record<string, { text: string; urgent: boolean } | null>>({});

  useEffect(() => {
    let active = true;
    for (const tool of toolsFor(role)) {
      pendingFor(tool)
        .then((value) => { if (active) setPending((current) => ({ ...current, [tool.href]: value })); })
        .catch(() => { if (active) setPending((current) => ({ ...current, [tool.href]: null })); });
    }
    return () => { active = false; };
  }, [role]);

  const firstName = session?.user.full_name.trim().split(/\s+/)[0] ?? "";
  return (
    <>
      <div className="page-intro staff-intro">
        {session?.user.school_scope && <SchoolLogo code={session.user.school_scope} height={56} />}
        <h1>Bonjour {firstName}</h1>
        <p className="muted">
          {roleLabel(role)}
          {session?.user.school_scope && !roleLabel(role).includes(session.user.school_scope.toUpperCase())
            ? ` · ${session.user.school_scope.toUpperCase()}` : ""}
        </p>
      </div>
      {tools.length === 0 ? (
        <div className="card empty">
          Aucun outil n&apos;est encore ouvert à votre rôle. Contactez l&apos;administrateur de la plateforme
          si vous avez besoin d&apos;un accès.
        </div>
      ) : (
        <div className="grid staff-tools">
          {tools.map((tool) => {
            const status = pending[tool.href];
            return (
              <Link href={tool.href} className="card link-card stack staff-tool" key={tool.href}>
                <h2 className="card-title">{tool.title}</h2>
                <p className="muted" style={{ margin: 0 }}>{tool.description}</p>
                <p
                  className={`staff-tool-status${status === undefined ? " loading-status" : ""}${status?.urgent ? " staff-tool-status-urgent" : ""}`}
                  aria-live="polite"
                >
                  {status ? <AnimatedCount key={status.text} text={status.text} /> : status === undefined ? "Chargement…" : "Ouvrir l'outil"}
                </p>
                <span className="staff-tool-open">
                  Ouvrir
                  <svg aria-hidden="true" viewBox="0 0 20 20" fill="none"><path d="M4.25 10h11.5m-4.5-4.5 4.5 4.5-4.5 4.5" /></svg>
                </span>
              </Link>
            );
          })}
        </div>
      )}
    </>
  );
}
