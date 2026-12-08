"use client";

import { useState } from "react";
import Link from "next/link";
import Banner from "@/components/ui/Banner";
import { BackArrow, DeleteIcon } from "@/components/ui/ActionIcons";
import { notify } from "@/components/ui/Snackbar";

const examples = [
  { status: "info", title: "Catalogue des formations", text: "Les candidatures pour la prochaine rentrée sont ouvertes." },
  { status: "success", title: "Document enregistré", text: "Le relevé de notes est prêt à être joint au dossier." },
  { status: "warning", title: "Pièce justificative manquante", text: "Ajoutez votre attestation avant d’envoyer votre dossier." },
  { status: "error", title: "Envoi interrompu", text: "Vérifiez votre connexion puis réessayez." },
] as const;

// From Uiverse.io by Priyanshu02020 - https://uiverse.io/Priyanshu02020/popular-puma-87
// MIT License, Copyright (c) Priyanshu02020
function LikeExample() {
  const [liked, setLiked] = useState(false);
  return (
    <button className="action-like" type="button" aria-pressed={liked} onClick={() => setLiked(!liked)}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="m11.645 20.91-.007-.003-.022-.012a15.247 15.247 0 0 1-.383-.218 25.18 25.18 0 0 1-4.244-3.17C4.688 15.36 2.25 12.174 2.25 8.25 2.25 5.322 4.714 3 7.688 3A5.5 5.5 0 0 1 12 5.052 5.5 5.5 0 0 1 16.313 3c2.973 0 5.437 2.322 5.437 5.25 0 3.925-2.438 7.111-4.739 9.256a25.175 25.175 0 0 1-4.244 3.17 15.147 15.147 0 0 1-.383.219l-.022.012-.007.004-.003.001a.752.752 0 0 1-.704 0l-.003-.001Z" />
      </svg>
      J’aime
      <span className="action-like-count" aria-hidden="true"><span>68</span><span>69</span></span>
    </button>
  );
}

export default function InterfaceDemo() {
  const [dismissed, setDismissed] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);

  return (
    <section className="campus-demo">
      <h1>Démo de l’interface</h1>
      <h2>Bannières de statut</h2>
      {examples.filter(({ status }) => !dismissed.includes(status)).map(({ status, title, text }) => (
        <Banner key={status} status={status} action={
          <button type="button" className="btn btn-sm" aria-label={`Masquer « ${title} »`}
            onClick={() => setDismissed([...dismissed, status])}>Masquer</button>
        }>
          <strong>{title}</strong>
          <p>{text}</p>
        </Banner>
      ))}
      {dismissed.length > 0 && <button type="button" className="btn" onClick={() => setDismissed([])}>Rétablir les bannières</button>}
      <h2>Notifications temporaires</h2>
      <div className="campus-demo-actions">
        {examples.map(({ status, title }) => (
          <button key={status} type="button" className="btn btn-sm" onClick={() => notify(title, status)}>
            {title}
          </button>
        ))}
      </div>
      <h2>Actions et chargement</h2>
      <div className="campus-demo-actions">
        <Link className="action-back" href="/"><BackArrow /><span>Retour à l’accueil</span></Link>
        <a className="btn action-download" href="/brand/iit-logo.png" download>Télécharger</a>
        <button className="btn action-delete" type="button" onClick={() => setDismissed(examples.map(({ status }) => status))}>
          <DeleteIcon /><span className="action-delete-label">Masquer toutes les bannières</span>
        </button>
        <LikeExample />
        <button type="button" className="btn" aria-pressed={loading} onClick={() => setLoading(!loading)}>Chargement</button>
      </div>
      {loading && <div className="campus-loader" role="status">Chargement…</div>}
    </section>
  );
}
