// Stockage du jeton JWT (visiteur ou connecté). Protégé : le stockage peut être indisponible.
const KEY = "smartcampus_token";
let memoryToken: string | null = null;

/** Rôle inscrit dans un jeton JWT (« guest », « admin »…), ou null s'il est illisible. */
export function tokenRole(token: string | null): string | null {
  if (!token) return null;
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.role === "string" ? payload.role : null;
  } catch { return null; }
}

export const tokenStore = {
  get(): string | null {
    if (memoryToken) return memoryToken;
    try { return typeof window !== "undefined" ? window.localStorage.getItem(KEY) : null; } catch { return null; }
  },
  set(token: string) {
    memoryToken = token;
    try { window.localStorage.setItem(KEY, token); } catch { /* ignoré */ }
  },
  clear() {
    memoryToken = null;
    try { window.localStorage.removeItem(KEY); } catch { /* ignoré */ }
  },
};
