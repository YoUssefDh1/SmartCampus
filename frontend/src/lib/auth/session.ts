// Session du compte connecté (candidat, responsable, admin…).
// Volontairement séparée du jeton visiteur du chat (token.ts) : le chat ne fonctionne
// qu'avec une session visiteur, se connecter ne doit donc pas la remplacer.
import type { AuthUser } from "@/types/api";

export interface AuthSession {
  accessToken: string;
  refreshToken: string;
  user: AuthUser;
}

const KEY = "smartcampus_session";
// undefined = pas encore lu depuis le stockage du navigateur.
let current: AuthSession | null | undefined;
const listeners = new Set<() => void>();

function isSession(value: unknown): value is AuthSession {
  if (!value || typeof value !== "object") return false;
  const session = value as Partial<AuthSession>;
  return typeof session.accessToken === "string" && typeof session.refreshToken === "string"
    && !!session.user && typeof session.user.role === "string" && typeof session.user.email === "string";
}

function read(): AuthSession | null {
  try {
    if (typeof window === "undefined") return null;
    const parsed: unknown = JSON.parse(window.localStorage.getItem(KEY) ?? "null");
    return isSession(parsed) ? parsed : null;
  } catch { return null; }
}

function emit() { listeners.forEach((listener) => listener()); }

export const sessionStore = {
  get(): AuthSession | null {
    if (current === undefined) current = read();
    return current;
  },
  set(session: AuthSession) {
    current = session;
    try { window.localStorage.setItem(KEY, JSON.stringify(session)); } catch { /* ignoré */ }
    emit();
  },
  clear() {
    current = null;
    try { window.localStorage.removeItem(KEY); } catch { /* ignoré */ }
    emit();
  },
  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    // Connexion ou déconnexion dans un autre onglet.
    const onStorage = (event: StorageEvent) => {
      if (event.key !== KEY) return;
      current = read();
      listener();
    };
    if (typeof window !== "undefined") window.addEventListener("storage", onStorage);
    return () => {
      listeners.delete(listener);
      if (typeof window !== "undefined") window.removeEventListener("storage", onStorage);
    };
  },
};

const STAFF_ROLES = new Set(["admin", "iit_manager", "isb_manager", "direction", "interviewer", "advisor"]);

/** Page d'accueil d'un compte selon son rôle. */
export function homeFor(role: string): string {
  return STAFF_ROLES.has(role) ? "/manager" : "/candidate";
}

/**
 * Où envoyer un compte après connexion : l'adresse demandée si son rôle peut l'ouvrir, sinon son
 * propre espace. Un responsable arrivé avec ?next=/candidate (lien d'un candidat, session précédente)
 * ne tombe pas sur « Espace réservé ».
 */
export function landingFor(role: string, next: string | null): string {
  const home = homeFor(role);
  if (!next) return home;
  const path = next.split(/[?#]/)[0];
  const candidateArea = path === "/candidate" || path.startsWith("/candidate/");
  const staffArea = path === "/manager" || path.startsWith("/manager/");
  if ((candidateArea || staffArea) && !path.startsWith(home)) return home;
  return next;
}

/** Destination de retour après connexion : uniquement un chemin interne (pas de //, pas de schéma). */
export function safeNext(next: string | null | undefined): string | null {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return null;
  return next;
}
