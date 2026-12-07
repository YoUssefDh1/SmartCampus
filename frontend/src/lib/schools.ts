// Identité et coordonnées des deux établissements, publiées par eux (logos fournis par les écoles,
// coordonnées tirées de la base de connaissances). Une seule source pour le pied de page, les cartes
// de formation, les fiches et l'aide du dossier candidat.

export interface SchoolBrand {
  code: "IIT" | "ISB";
  name: string;
  /** Logo complet (emblème + nom), pour les grandes surfaces claires. */
  logo: string;
  /** Emblème seul, pour repérer l'école à petite taille. */
  emblem: string;
  /** Largeur / hauteur des deux images, pour réserver leur place avant chargement. */
  logoRatio: number;
  emblemRatio: number;
  email: string;
  phone: string;
  tel: string;
  address: string | null;
}

export const SCHOOLS: SchoolBrand[] = [
  {
    code: "IIT", name: "Institut International de Technologie",
    logo: "/brand/iit-logo.png", emblem: "/brand/iit-emblem.png", logoRatio: 433 / 240, emblemRatio: 150 / 160,
    email: "info@iit.tn", phone: "+216 74 465 020", tel: "+21674465020", address: null,
  },
  {
    code: "ISB", name: "International School of Business",
    logo: "/brand/isb-logo.png", emblem: "/brand/isb-emblem.png", logoRatio: 350 / 240, emblemRatio: 123 / 160,
    email: "info@isb.ens.tn", phone: "+216 74 248 222", tel: "+21674248222", address: "Route de Tunis Km 10, Sfax",
  },
];

/** L'école d'un code catalogue (« IIT », « isb »…), ou null si elle n'a pas d'identité connue. */
export function schoolBrand(code: string | null | undefined): SchoolBrand | null {
  if (!code) return null;
  const upper = code.trim().toUpperCase();
  return SCHOOLS.find((school) => school.code === upper) ?? null;
}
