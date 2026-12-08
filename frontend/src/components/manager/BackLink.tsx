"use client";
import Link from "next/link";
import { toolsFor } from "@/lib/auth/roles";
import { useSession } from "@/lib/auth/useSession";
import { BackArrow } from "@/components/ui/ActionIcons";

/** Retour à l'accueil de l'espace responsable, en tête de chaque outil. */
export default function BackLink() {
  const session = useSession();
  // Rôle à un seul outil : l'accueil de l'espace renverrait ici même.
  if (session && toolsFor(session.user.role).length <= 1) return null;
  return (
    <Link href="/manager" className="action-back">
      <BackArrow />
      <span>Espace responsable</span>
    </Link>
  );
}
