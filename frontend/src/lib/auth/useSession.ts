"use client";
import { useSyncExternalStore } from "react";
import { sessionStore, type AuthSession } from "./session";

/** Session courante, mise à jour à la connexion et à la déconnexion (null côté serveur). */
export function useSession(): AuthSession | null {
  return useSyncExternalStore(sessionStore.subscribe, sessionStore.get, () => null);
}
