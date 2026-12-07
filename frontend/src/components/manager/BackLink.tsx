"use client";
import Link from "next/link";
import { toolsFor } from "@/lib/auth/roles";
import { useSession } from "@/lib/auth/useSession";

/** Retour à l'accueil de l'espace responsable, en tête de chaque outil. */
export default function BackLink() {
  const session = useSession();
  // Rôle à un seul outil : l'accueil de l'espace renverrait ici même.
  if (session && toolsFor(session.user.role).length <= 1) return null;
  return (
    <Link href="/manager" className="back-link">
      <svg aria-hidden="true" viewBox="0 0 20 20" fill="none"><path d="M15.75 10H4.25m4.5-4.5L4.25 10l4.5 4.5" /></svg>
      Espace responsable
    </Link>
  );
}
