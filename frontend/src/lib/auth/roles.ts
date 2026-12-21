// Vocabulaire unique des rôles et des outils du personnel : la barre de navigation, l'espace
// responsable et les pages réservées l'utilisent tous, pour qu'un rôle porte partout le même nom.

/** Responsables académiques : un par établissement, limité à son école (préfixe du rôle). */
export const MANAGER_ROLES = ["iit_manager", "isb_manager", "2i2s_manager", "isa_manager"];

/** Tout le personnel : il travaille dans l'espace responsable, pas dans le dossier candidat. */
export const STAFF_ROLES = ["admin", ...MANAGER_ROLES, "direction", "interviewer", "advisor"];

export const ROLE_LABELS: Record<string, string> = {
  candidate: "Candidat",
  admin: "Administrateur",
  iit_manager: "Responsable académique IIT",
  isb_manager: "Responsable académique ISB",
  "2i2s_manager": "Responsable académique 2I2S",
  isa_manager: "Responsable académique ISA",
  direction: "Direction",
  interviewer: "Chargé d'entretiens",
  advisor: "Conseiller d'orientation",
};

export function roleLabel(role: string): string {
  return ROLE_LABELS[role] ?? role;
}

/** Libellé de la barre de navigation : « Responsable 2I2S » plutôt que le titre complet. */
export function roleShortLabel(role: string): string {
  return MANAGER_ROLES.includes(role) ? `Responsable ${role.split("_")[0].toUpperCase()}` : roleLabel(role);
}

export interface StaffTool {
  href: string;
  label: string;          // libellé court (navigation)
  title: string;          // titre de la carte dans l'espace responsable
  description: string;
  roles: string[];
}

/** Outils réellement disponibles, par rôle. Un outil absent d'ici n'est montré à personne. */
export const STAFF_TOOLS: StaffTool[] = [
  {
    href: "/manager/agent", label: "Agent IA", title: "Paramètres de l'agent",
    description: "Activer les outils, choisir les sources officielles et gérer les documents consultables.",
    roles: ["admin", ...MANAGER_ROLES, "direction"],
  },
  {
    href: "/manager/preregistrations", label: "Préinscriptions", title: "Préinscriptions",
    description: "Étudier les demandes des candidats, consulter leur dossier et rendre une décision motivée.",
    roles: ["admin", ...MANAGER_ROLES, "direction", "advisor"],
  },
  {
    href: "/manager/catalog", label: "Catalogue", title: "Catalogue des formations",
    description: "Formations, spécialités, programmes, matières, conditions d'admission, frais et modalités de paiement.",
    roles: ["admin", ...MANAGER_ROLES, "direction"],
  },
  {
    href: "/manager/documents", label: "Documents", title: "Documents officiels",
    description: "Gérer les documents officiels des formations et leur synchronisation avec l'assistant.",
    roles: ["admin", ...MANAGER_ROLES, "direction"],
  },
  {
    href: "/manager/equivalence-reports", label: "Pré-analyses", title: "Pré-analyses d'équivalence",
    description: "Examiner les pré-analyses jointes par les candidats et indiquer si chacune est retenue.",
    roles: ["admin", ...MANAGER_ROLES],
  },
  {
    href: "/manager/appointments", label: "Entretiens", title: "Entretiens",
    description: "Publier vos disponibilités, confirmer les demandes d'entretien et suivre les rendez-vous.",
    roles: ["interviewer"],
  },
];

export function toolsFor(role: string): StaffTool[] {
  return STAFF_TOOLS.filter((tool) => tool.roles.includes(role));
}
