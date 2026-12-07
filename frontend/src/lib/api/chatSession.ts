const KEY = "smartcampus_conversation_id";
// « Nouvelle conversation » cliqué, mais aucun message encore envoyé : la conversation n'existe pas
// encore côté serveur. Ce repère survit au rechargement (F5) pour ne pas rouvrir l'ancienne.
const FRESH_KEY = "smartcampus_conversation_fresh";
let memorySessionId: string | null = null;
let memoryFresh = false;

function storage(): Storage | null {
  try { return typeof window !== "undefined" ? window.localStorage : null; } catch { return null; }
}

export const chatSessionStore = {
  get(): string | null {
    if (memorySessionId) return memorySessionId;
    try { return storage()?.getItem(KEY) ?? null; } catch { return null; }
  },
  set(sessionId: string) {
    memorySessionId = sessionId;
    memoryFresh = false;
    try {
      storage()?.setItem(KEY, sessionId);
      storage()?.removeItem(FRESH_KEY);
    } catch { /* storage can be unavailable */ }
  },
  clear() {
    memorySessionId = null;
    memoryFresh = false;
    try {
      storage()?.removeItem(KEY);
      storage()?.removeItem(FRESH_KEY);
    } catch { /* storage can be unavailable */ }
  },
  /** Oublie la conversation en cours et retient qu'une nouvelle a été demandée. */
  startFresh() {
    this.clear();
    memoryFresh = true;
    try { storage()?.setItem(FRESH_KEY, "1"); } catch { /* storage can be unavailable */ }
  },
  isFresh(): boolean {
    if (memoryFresh) return true;
    try { return storage()?.getItem(FRESH_KEY) === "1"; } catch { return false; }
  },
};
