// Vocabulaire unique des rôles et des outils du personnel : la barre de navigation, l'espace
// responsable et les pages réservées l'utilisent tous, pour qu'un rôle porte partout le même nom.

export const ROLE_LABELS: Record<string, string> = {
  candidate: "Candidat",
  admin: "Administrateur",
  iit_manager: "Responsable académique IIT",
  isb_manager: "Responsable académique ISB",
  direction: "Direction",
  interviewer: "Chargé d'entretiens",
  advisor: "Conseiller d'orientation",
};

export function roleLabel(role: string): string {
  return ROLE_LABELS[role] ?? role;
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
    href: "/manager/preregistrations", label: "Préinscriptions", title: "Préinscriptions",
    description: "Étudier les demandes des candidats, consulter leur dossier et rendre une décision motivée.",
    roles: ["admin", "iit_manager", "isb_manager", "direction", "advisor"],
  },
  {
    href: "/manager/catalog", label: "Catalogue", title: "Catalogue des formations",
    description: "Formations, spécialités, programmes, matières, conditions d'admission, frais et modalités de paiement.",
    roles: ["admin", "iit_manager", "isb_manager", "direction"],
  },
  {
    href: "/manager/equivalence-reports", label: "Pré-analyses", title: "Pré-analyses d'équivalence",
    description: "Examiner les pré-analyses jointes par les candidats et indiquer si chacune est retenue.",
    roles: ["admin", "iit_manager", "isb_manager"],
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
