"use client";
// Le parcours de candidature sur l'accueil, adapté à qui regarde : un visiteur est invité à créer son
// compte, un candidat connecté retourne à son dossier, le personnel ne voit pas cette section (elle
// ne s'adresse pas à lui).
import Link from "next/link";
import { homeFor } from "@/lib/auth/session";
import { useSession } from "@/lib/auth/useSession";

function ArrowIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
      <path d="M4.25 10h11.5m-4.5-4.5 4.5 4.5-4.5 4.5" />
    </svg>
  );
}

// Le parcours tel que l'espace candidat le présente ensuite : mêmes cinq étapes, même ordre.
const STEPS = [
  { title: "Préinscription", text: "Créez votre compte, choisissez la formation et la rentrée, vérifiez le récapitulatif puis envoyez." },
  { title: "Documents", text: "Déposez votre relevé de notes : les matières sont lues automatiquement." },
  { title: "Pré-analyse", text: "Pour les cycles ingénieur, comparez vos matières au programme officiel.", optional: true },
  { title: "Entretien", text: "Réservez un créneau proposé par l'établissement et confirmez-le." },
  { title: "Décision", text: "Un responsable de l'établissement étudie votre dossier et vous répond dans votre espace." },
];

export default function HomeApplySteps() {
  const session = useSession();
  const role = session?.user.role ?? null;
  if (role && homeFor(role) === "/manager") return null;

  return (
    <section className="home-section home-apply" aria-labelledby="home-steps-title">
      <h2 id="home-steps-title">Comment se passe la candidature</h2>
      <ol className="home-steps" role="list">
        {STEPS.map((step, index) => (
          <li key={step.title}>
            <span className="home-step-index" aria-hidden="true">{index + 1}</span>
            <div className="home-step-copy">
              <h3>{step.title}{step.optional && <> <span className="home-step-optional">Facultatif</span></>}</h3>
              <p>{step.text}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="hero-actions">
        {role === "candidate" ? (
          <Link href="/candidate" className="btn">Ouvrir mon dossier <ArrowIcon /></Link>
        ) : (
          <>
            <Link href="/register?next=/candidate" className="btn">Commencer ma candidature <ArrowIcon /></Link>
            <Link href="/login?next=/candidate" className="btn btn-secondary">J&apos;ai déjà un compte</Link>
          </>
        )}
      </div>
    </section>
  );
}
