// Client HTTP unique vers le backend : base URL, jeton JWT, timeout, et conversion des erreurs en ApiError.
import { devRoleStore } from "./devRole";
import { ApiError } from "./errors";
import { tokenRole, tokenStore } from "./token";
import { sessionStore } from "@/lib/auth/session";
import type { ApiErrorBody } from "@/types/api";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
const TIMEOUT_MS = 15000;
const DEFAULT_CHAT_TIMEOUT_MS = 130_000;
export const CHAT_TIMEOUT_MS = (() => {
  const configured = process.env.NEXT_PUBLIC_CHAT_TIMEOUT_MS;
  if (configured === undefined) return DEFAULT_CHAT_TIMEOUT_MS;

  const timeout = Number(configured);
  if (!Number.isSafeInteger(timeout) || timeout <= 0) {
    throw new Error("NEXT_PUBLIC_CHAT_TIMEOUT_MS must be a positive integer.");
  }
  return timeout;
})();

export type Query = Record<string, string | number | boolean | undefined | null>;
interface Options { method?: string; body?: unknown; query?: Query; signal?: AbortSignal; timeoutMs?: number }

// Appelé quand le backend répond 401 (ex. rediriger vers la connexion). Défini par l'application.
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: () => void) { onUnauthorized = fn; }

// Routes qui n'envoient aucun jeton (elles en délivrent un).
const ANONYMOUS_PATHS = new Set(["/auth/login", "/auth/register", "/auth/refresh", "/auth/logout", "/auth/guest"]);

type Credential = { kind: "account" | "guest"; token: string } | null;

/** Le chat utilise l'identité candidat si elle existe, sinon la session visiteur. */
function credentialFor(path: string): Credential {
  if (ANONYMOUS_PATHS.has(path)) return null;
  const guest = tokenStore.get();
  const account = sessionStore.get();
  if (path.startsWith("/chat")) {
    if (account?.user.role === "candidate") return { kind: "account", token: account.accessToken };
    return guest ? { kind: "guest", token: guest } : null;
  }
  if (account) return { kind: "account", token: account.accessToken };
  return guest ? { kind: "guest", token: guest } : null;
}

function authHeaders(path: string, credential: Credential): Record<string, string> {
  // Le jeton visiteur du chat ne donne aucun droit sur la gestion du catalogue : il ne doit pas
  // remplacer le rôle de démonstration (voir devRole.ts).
  const catalogDemo = path.startsWith("/catalog") && (!credential || tokenRole(credential.token) === "guest");
  if (catalogDemo) return { "X-Dev-Role": devRoleStore.get() };
  return credential ? { Authorization: `Bearer ${credential.token}` } : {};
}

let refreshing: Promise<boolean> | null = null;

/** Renouvelle le jeton d'accès du compte (une seule fois pour plusieurs requêtes simultanées).
 * Échec : la session est fermée. */
export function refreshAccountSession(): Promise<boolean> {
  refreshing ??= (async () => {
    const session = sessionStore.get();
    if (!session) return false;
    try {
      const res = await fetch(API_URL + "/auth/refresh", {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: session.refreshToken }),
      });
      if (!res.ok) throw new Error(String(res.status));
      const data = await res.json() as { access_token: string; refresh_token: string };
      // La session a pu être fermée pendant la requête (déconnexion) : ne pas la recréer.
      if (sessionStore.get()?.refreshToken !== session.refreshToken) return false;
      sessionStore.set({ ...session, accessToken: data.access_token, refreshToken: data.refresh_token });
      return true;
    } catch {
      if (sessionStore.get()?.refreshToken === session.refreshToken) sessionStore.clear();
      return false;
    }
  })().finally(() => { refreshing = null; });
  return refreshing;
}

async function send(path: string, init: { method?: string; body?: BodyInit; headers: Record<string, string>; query?: Query;
  signal?: AbortSignal; timeoutMs?: number }): Promise<{ res: Response; credential: Credential }> {
  const url = new URL(API_URL + path);
  Object.entries(init.query ?? {}).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v)); });

  const attempt = async () => {
    const credential = credentialFor(path);
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), init.timeoutMs ?? TIMEOUT_MS);
    init.signal?.addEventListener("abort", () => controller.abort());
    try {
      const res = await fetch(url.toString(), {
        method: init.method ?? "GET",
        headers: { ...init.headers, ...authHeaders(path, credential) },
        body: init.body,
        signal: controller.signal,
      });
      return { res, credential };
    } catch (e) {
      if ((e as Error).name === "AbortError") throw new ApiError(0, "TIMEOUT", "Délai dépassé");
      throw new ApiError(0, "NETWORK_ERROR", "Serveur injoignable");
    } finally {
      clearTimeout(timer);
    }
  };

  const first = await attempt();
  // Jeton d'accès expiré (30 min) : on le renouvelle une fois, puis on rejoue la requête.
  if (first.res.status === 401 && first.credential?.kind === "account" && await refreshAccountSession()) {
    return attempt();
  }
  return first;
}

async function toApiError(res: Response, credential: Credential): Promise<ApiError> {
  let data: unknown = null;
  try { data = await res.json(); } catch { /* corps vide ou non JSON */ }
  const err = (data as ApiErrorBody | null)?.error;
  const apiError = new ApiError(res.status, err?.code ?? "HTTP_ERROR", err?.message ?? res.statusText,
    err?.details ?? [], err?.request_id ?? null);
  if (res.status === 401 && credential) {
    // Visiteur expiré : nouvelle session au prochain message. Compte : le renouvellement a échoué.
    if (credential.kind === "guest") tokenStore.clear();
    else sessionStore.clear();
    onUnauthorized?.();
  }
  return apiError;
}

export async function request<T>(path: string, opts: Options = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  const isForm = typeof FormData !== "undefined" && opts.body instanceof FormData;
  if (opts.body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  const body = opts.body === undefined ? undefined : isForm ? (opts.body as FormData) : JSON.stringify(opts.body);

  const { res, credential } = await send(path, {
    method: opts.method, body, headers, query: opts.query, signal: opts.signal, timeoutMs: opts.timeoutMs,
  });
  if (res.status === 204) return undefined as T;
  if (!res.ok) throw await toApiError(res, credential);

  let data: unknown = null;
  try { data = await res.json(); } catch { /* corps vide ou non JSON */ }
  return data as T;
}

export async function requestFile(path: string): Promise<Blob> {
  const { res, credential } = await send(path, { headers: { Accept: "*/*" } });
  if (!res.ok) throw await toApiError(res, credential);
  return res.blob();
}
