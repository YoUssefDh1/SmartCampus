// Connexion, inscription et déconnexion d'un compte.
import { authApi } from "@/lib/api/services";
import type { AuthUser } from "@/types/api";
import { sessionStore } from "./session";

export async function signIn(email: string, password: string): Promise<AuthUser> {
  const result = await authApi.login(email.trim(), password);
  sessionStore.set({ accessToken: result.access_token, refreshToken: result.refresh_token, user: result.user });
  return result.user;
}

/** Crée un compte candidat puis ouvre sa session. */
export async function signUp(fullName: string, email: string, password: string): Promise<AuthUser> {
  await authApi.register(fullName.trim(), email.trim(), password);
  return signIn(email, password);
}

/** Ferme la session tout de suite ; la révocation côté serveur est faite en arrière-plan. */
export function signOut(): void {
  const session = sessionStore.get();
  sessionStore.clear();
  if (session) void authApi.logout(session.refreshToken).catch(() => { /* jeton déjà invalide */ });
}
