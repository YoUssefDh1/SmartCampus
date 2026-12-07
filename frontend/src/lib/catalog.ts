// Libellés français et formats du catalogue (une seule source pour toutes les pages).
import type {
  Cycle, FeeType, PaymentMethod, PublicationStatus, RequirementCategory, RequirementKind, Visibility,
} from "@/types/api";

export const CYCLES: Record<Cycle, string> = {
  preparatory: "Préparatoire", engineering: "Ingénierie", bachelor: "Licence", master: "Master", other: "Autre",
};

export const FEE_TYPES: Record<FeeType, string> = {
  application: "Frais de dossier", registration: "Frais d'inscription", tuition: "Frais de scolarité",
  other: "Autres frais",
};

export const REQUIREMENT_CATEGORIES: Record<RequirementCategory, string> = {
  admission: "Condition d'admission", prerequisite: "Prérequis",
};

export const REQUIREMENT_KINDS: Record<RequirementKind, string> = {
  bac_series: "Série du baccalauréat", minimum_average: "Moyenne minimale", prior_diploma: "Diplôme requis",
  entrance_exam: "Concours / entretien", document: "Pièce à fournir", skill: "Compétence", other: "Autre",
};

export const PAYMENT_METHODS: Record<PaymentMethod, string> = {
  cash: "Espèces", bank_transfer: "Virement", check: "Chèque", card: "Carte bancaire", online: "Paiement en ligne",
};

export const STATUSES: Record<PublicationStatus, string> = {
  draft: "Brouillon", published: "Publié", archived: "Archivé",
};

export const VISIBILITIES: Record<Visibility, { label: string; hint: string }> = {
  visible: { label: "En ligne", hint: "Publié et valide aujourd'hui : visible par les candidats et l'agent IA" },
  scheduled: { label: "Programmé", hint: "Publié, mais la période de validité n'a pas commencé" },
  expired: { label: "Expiré", hint: "Publié, mais la période de validité est terminée" },
  draft: { label: "Brouillon", hint: "Non publié : invisible pour les candidats" },
  archived: { label: "Archivé", hint: "Historique : invisible et non modifiable" },
};

export const LANGUAGES: Record<string, string> = { fr: "Français", en: "Anglais", ar: "Arabe" };

export function money(amount: number | null | undefined, currency = "TND"): string {
  if (amount === null || amount === undefined) return "—";
  return `${new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 0, maximumFractionDigits: 3 }).format(amount)} ${currency}`;
}

export function day(value: string | null | undefined): string {
  if (!value) return "—";
  const [y, m, d] = value.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}

export function validity(from: string | null, until: string | null): string {
  if (!from && !until) return "Sans limite";
  if (from && until) return `${day(from)} → ${day(until)}`;
  return from ? `À partir du ${day(from)}` : `Jusqu'au ${day(until)}`;
}

/** Année universitaire en cours : septembre -> août (nov. 2026 => 2026-2027). */
export function currentAcademicYear(now = new Date()): string {
  const y = now.getFullYear();
  return now.getMonth() >= 8 ? `${y}-${y + 1}` : `${y - 1}-${y}`;
}

export function academicYears(count = 4): string[] {
  const start = Number(currentAcademicYear().slice(0, 4)) - 1;
  return Array.from({ length: count }, (_, i) => `${start + i}-${start + i + 1}`);
}

/** Champs de formulaire -> valeurs API : "" => null, nombres convertis. */
export const blankToNull = (v: string): string | null => (v.trim() === "" ? null : v.trim());
export const toNumber = (v: string): number | null => (v.trim() === "" ? null : Number(v.replace(",", ".")));
export const str = (v: string | number | null | undefined): string => (v === null || v === undefined ? "" : String(v));

/** Quelques descriptions sont fournies en anglais par l'établissement : on le signale (lecteurs d'écran compris). */
const EN_WORDS = new Set(["the", "and", "of", "with", "for", "students", "program", "is", "a", "an", "to", "in", "on",
  "provides", "careers", "career", "foundation", "skills", "such", "as", "their", "this", "that", "are"]);
const FR_WORDS = new Set(["le", "la", "les", "et", "des", "du", "pour", "une", "est", "en", "un", "aux", "au", "dans", "sur"]);

export function looksEnglish(text: string): boolean {
  const words = text.toLowerCase().split(/[^a-zà-ÿ']+/);
  const en = words.filter((w) => EN_WORDS.has(w)).length;
  const fr = words.filter((w) => FR_WORDS.has(w)).length;
  // Courts textes (« Provides a foundation for… ») : deux mots-outils anglais et aucun français suffisent.
  return en > fr * 2 && (en >= 3 || (en >= 2 && fr === 0));
}

/** Débouchés saisis en un seul paragraphe (« a ; b ; c » ou une ligne par métier) : on en fait une liste. */
export function splitOutcomes(text: string): string[] {
  // Débouchés regroupés par parcours (« Parcours GLID : … Parcours ARSI : … ») : un élément par parcours.
  const tracks = text.split(/(?=\bParcours\s+[A-Z])/).map((part) => part.trim().replace(/\.$/, "")).filter(Boolean);
  if (tracks.length > 1) return tracks;
  const parts = text.split(/\n+|;|•|\s-\s/).map((part) => part.replace(/^[\s\-–*]+|[\s.]+$/g, "")).filter(Boolean);
  return parts.length > 2 ? parts : [];
}
