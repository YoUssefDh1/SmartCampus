"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import { homeFor, sessionStore } from "@/lib/auth/session";
import { useSession } from "@/lib/auth/useSession";

const noop = () => () => {};

/** Affiche `children` seulement pour un compte connecté ayant l'un des rôles demandés ;
 * sinon renvoie vers la connexion (puis ramène ici). */
export default function RequireAccount({ roles, children }: { roles: string[]; children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const session = useSession();
  // false pendant le rendu serveur et l'hydratation : la session n'est lisible qu'ensuite.
  const hydrated = useSyncExternalStore(noop, () => true, () => false);

  useEffect(() => {
    // Lu directement dans le stockage : évite de rediriger avant que la session soit chargée.
    // On garde la requête et l'ancre (formation choisie, étape du dossier) pour y revenir après connexion.
    const here = `${pathname}${window.location.search}${window.location.hash}`;
    if (!sessionStore.get()) router.replace(`/login?next=${encodeURIComponent(here)}`);
  }, [session, pathname, router]);

  if (!hydrated || !session) return <p className="muted loading-status" role="status">Chargement…</p>;

  if (!roles.includes(session.user.role)) {
    return (
      <section className="auth-page">
        <div className="auth-panel">
          <h1>Espace réservé</h1>
          <p className="muted">
            {roles.includes("candidate")
              ? "Cet espace est réservé aux comptes candidats. Vous êtes connecté avec un compte du personnel."
              : "Votre compte n'a pas accès à cet espace. Connectez-vous avec un compte autorisé."}
          </p>
          <Link className="btn" href={homeFor(session.user.role)}>Aller à mon espace</Link>
        </div>
      </section>
    );
  }
  return <>{children}</>;
}
