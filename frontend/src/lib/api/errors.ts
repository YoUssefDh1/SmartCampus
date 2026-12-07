// Noms des champs tels que le candidat les voit dans les formulaires.
const FIELD_LABELS: Record<string, string> = {
  full_name: "Prénom et nom", email: "Adresse e-mail", password: "Mot de passe",
  program_id: "Formation", specialty_id: "Spécialité", academic_year: "Année académique",
  phone: "Téléphone", school_level: "Niveau scolaire", declared_average: "Moyenne déclarée",
  starts_at: "Début", ends_at: "Fin", location_or_link: "Salle ou lien", comment: "Commentaire",
  decision_comment: "Commentaire", name: "Nom", code: "Code", amount: "Montant", file: "Fichier",
  doc_type: "Type de document", message: "Message", description: "Description",
  acknowledge_missing: "Dossier",
};

// Messages de validation les plus courants, traduits ; les autres restent tels quels.
const ISSUES: [RegExp, (m: RegExpMatchArray) => string][] = [
  [/^Field required$/i, () => "champ obligatoire"],
  [/^String should have at least (\d+) characters?$/i, (m) => `${m[1]} caractères minimum`],
  [/^String should have at most (\d+) characters?$/i, (m) => `${m[1]} caractères maximum`],
  [/^Input should be greater than or equal to (.+)$/i, (m) => `doit être au moins ${m[1]}`],
  [/^Input should be less than or equal to (.+)$/i, (m) => `doit être au plus ${m[1]}`],
  [/^value is not a valid email address.*$/i, () => "adresse e-mail invalide"],
  [/^Input should be a valid (?:number|integer|decimal).*$/i, () => "nombre attendu"],
  [/^Input should be a valid (?:datetime|date).*$/i, () => "date invalide"],
  [/^Input should be a valid UUID.*$/i, () => "valeur à choisir dans la liste"],
  [/^String should match pattern.*$/i, () => "format invalide"],
  [/^no_transcript$/, () => "aucun relevé de notes déposé"],
  [/^no_interview$/, () => "aucun entretien passé"],
];

function translateIssue(issue: string): string {
  for (const [pattern, render] of ISSUES) {
    const match = issue.match(pattern);
    if (match) return render(match);
  }
  return issue;
}

// Erreur unique levée par le client API : le reste de l'application ne manipule jamais de réponse brute.
export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown[];
  requestId: string | null;

  constructor(status: number, code: string, message: string, details: unknown[] = [], requestId: string | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }

  /**
   * La référence technique n'aide que pour une panne : une erreur de saisie (4xx) se corrige
   * sans contacter le support, la montrer ferait croire à un incident.
   */
  get showsSupportReference(): boolean {
    return !!this.requestId && (this.status === 0 || this.status >= 500);
  }

  /** Message lisible par le candidat, selon le type d'erreur. */
  get userMessage(): string {
    switch (this.code) {
      case "NETWORK_ERROR": return "Connexion au service impossible. Vérifiez votre connexion internet, puis réessayez.";
      case "TIMEOUT": return "Le serveur met trop de temps à répondre. Réessayez.";
      case "UNAUTHORIZED":
      case "INVALID_REFRESH_TOKEN": return "Votre session a expiré. Veuillez vous reconnecter.";
      case "INVALID_CREDENTIALS": return "Adresse e-mail ou mot de passe incorrect.";
      case "ACCOUNT_DISABLED": return "Ce compte a été désactivé. Contactez l'établissement.";
      case "EMAIL_ALREADY_EXISTS": return "Un compte existe déjà avec cette adresse e-mail. Connectez-vous.";
      case "FORBIDDEN": return "Vous n'avez pas accès à cette ressource.";
      case "NOT_FOUND": return this.message || "Ressource introuvable.";
      case "VALIDATION_ERROR":
        return this.message && this.message !== "Données invalides." ? this.message : "Certaines données sont invalides.";
      case "CONFLICT": return this.message || "Cette opération entre en conflit avec des données existantes.";
      case "DATABASE_UNAVAILABLE": return "Le service est momentanément indisponible. Réessayez dans un instant.";
      case "NOT_IMPLEMENTED": return "Cette fonctionnalité n'est pas encore disponible.";
      case "AI_UNAVAILABLE": return "L'assistant est momentanément indisponible. Réessayez dans un instant.";
      case "TOO_MANY_REQUESTS": return "Vous envoyez des messages un peu vite. Patientez une minute, puis réessayez.";
      case "GUEST_QUOTA_EXCEEDED":
        return "Vous avez utilisé tous les messages gratuits de cette session.";
      default: return this.message || "Une erreur est survenue. Réessayez.";
    }
  }

  /** Détails de validation lisibles : « champ : problème ». */
  get detailMessages(): string[] {
    return this.details.flatMap((d) => {
      if (!d || typeof d !== "object") return [];
      const { field, issue } = d as { field?: string; issue?: string };
      if (!issue) return [];
      const text = translateIssue(issue.replace(/^Value error, /, ""));
      const key = field?.split(".").pop() ?? "";
      const label = FIELD_LABELS[key] ?? (key && !/^\d+$/.test(key) ? key : "");
      return [label ? `${label} : ${text}` : text];
    });
  }
}
