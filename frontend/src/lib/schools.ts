// Identité et coordonnées des établissements, publiées par eux (logos fournis par les écoles,
// coordonnées tirées de la base de connaissances). Une seule source pour le pied de page, les cartes
// de formation, les fiches et l'aide du dossier candidat.
//
// Une école sans logo s'affiche avec son sigle ; une coordonnée inconnue est simplement absente :
// rien n'est inventé. Pour compléter une école, renseigner ici ses fichiers et ses contacts.

export interface SchoolBrand {
  code: string;
  name: string;
  /** « l'IIT », « le 2I2S » : le sigle avec son article, pour les phrases. */
  the: string;
  /** « de l'IIT », « du 2I2S ». */
  of: string;
  /** Logo complet (emblème + nom), pour les grandes surfaces claires. */
  logo?: string;
  /** Emblème seul, pour repérer l'école à petite taille. */
  emblem?: string;
  /** Largeur / hauteur des images, pour réserver leur place avant chargement. */
  logoRatio?: number;
  emblemRatio?: number;
  email?: string;
  phone?: string;
  tel?: string;
  website?: string;
  address?: string;
}

export const SCHOOLS: SchoolBrand[] = [
  {
    code: "IIT", name: "Institut International de Technologie", the: "l'IIT", of: "de l'IIT",
    logo: "/brand/iit-logo.png", emblem: "/brand/iit-emblem.png", logoRatio: 433 / 240, emblemRatio: 150 / 160,
    email: "info@iit.tn", phone: "+216 74 465 020", tel: "+21674465020",
  },
  {
    code: "ISB", name: "International School of Business", the: "l'ISB", of: "de l'ISB",
    logo: "/brand/isb-logo.png", emblem: "/brand/isb-emblem.png", logoRatio: 350 / 240, emblemRatio: 123 / 160,
    email: "info@isb.ens.tn", phone: "+216 74 248 222", tel: "+21674248222", address: "Route de Tunis Km 10, Sfax",
  },
  {
    code: "2I2S", name: "Institut International des Sciences de Santé", the: "le 2I2S", of: "du 2I2S",
    logo: "/brand/2i2s-logo.png", emblem: "/brand/2i2s-emblem.png", logoRatio: 552 / 240, emblemRatio: 140 / 160,
    website: "https://2i2s.tn",
  },
  {
    // Section architecture de l'IIT : la fiche renvoie vers l'administration générale de l'IIT.
    code: "ISA", name: "International School of Architecture", the: "l'ISA", of: "de l'ISA",
    logo: "/brand/isa-logo.png", emblem: "/brand/isa-emblem.png", logoRatio: 411 / 240, emblemRatio: 113 / 160,
    email: "info@iit.tn", phone: "+216 74 465 020", tel: "+21674465020", website: "https://isa.tn",
  },
];

/** Les sigles en une phrase : « l'IIT, l'ISB, le 2I2S et l'ISA ». */
export function schoolsSentence(form: "the" | "of" = "the"): string {
  const parts = SCHOOLS.map((school) => school[form]);
  return parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} et ${parts[parts.length - 1]}`;
}

/** L'école d'un code catalogue (« IIT », « isb »…), ou null si elle n'a pas d'identité connue. */
export function schoolBrand(code: string | null | undefined): SchoolBrand | null {
  if (!code) return null;
  const upper = code.trim().toUpperCase();
  return SCHOOLS.find((school) => school.code === upper) ?? null;
}
