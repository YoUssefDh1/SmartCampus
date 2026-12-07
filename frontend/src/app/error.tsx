"use client";
import Link from "next/link";
import { useEffect } from "react";

export default function ErrorPage({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="status-page">
      <h1>Cette page n&apos;a pas pu s&apos;afficher</h1>
      <p>Un problème inattendu est survenu. Vos informations enregistrées ne sont pas perdues.</p>
      <div className="hero-actions">
        <button className="btn" type="button" onClick={() => retry()}>Réessayer</button>
        <Link href="/" className="btn btn-secondary">Retour à l&apos;accueil</Link>
      </div>
    </div>
  );
}
