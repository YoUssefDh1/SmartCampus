import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Données personnelles · SmartCampus AI" };

export default function PrivacyPage() {
  return (
    <article className="prose legal">
      <h1>Vos données personnelles</h1>
      <p>
        SmartCampus vous aide à vous orienter et à déposer une préinscription auprès de l&apos;IIT ou de
        l&apos;ISB. Cette page explique quelles informations sont enregistrées et à quoi elles servent.
      </p>

      <h2>Ce que nous enregistrons</h2>
      <ul>
        <li><strong>Votre compte</strong> : nom, adresse email et mot de passe (chiffré).</li>
        <li><strong>Votre préinscription</strong> : formation choisie, année, téléphone, niveau actuel et moyenne déclarée.</li>
        <li><strong>Vos documents</strong> : relevés de notes et descriptifs de matières, avec les matières qui en sont lues.</li>
        <li><strong>Vos pré-analyses</strong> : les comparaisons entre vos matières et un programme officiel.</li>
        <li><strong>Vos entretiens</strong> : créneaux réservés, confirmés ou annulés.</li>
        <li><strong>Vos conversations avec l&apos;assistant</strong>, pour que vous puissiez les reprendre.</li>
      </ul>

      <h2>À quoi elles servent</h2>
      <p>
        Uniquement à étudier votre candidature et à vous répondre. Elles sont consultées par le personnel de
        l&apos;établissement concerné : responsables académiques, chargés d&apos;entretiens et direction. Elles
        ne sont ni vendues ni utilisées à des fins publicitaires.
      </p>

      <h2>Votre accord</h2>
      <p>
        Le traitement de votre préinscription repose sur l&apos;accord que vous donnez en cochant la case
        prévue au moment de l&apos;envoi. Sans cet accord, la demande n&apos;est pas transmise.
      </p>

      <h2>Vos droits</h2>
      <p>
        Vous pouvez demander à consulter, corriger ou supprimer vos informations en écrivant à
        l&apos;établissement concerné : <a href="mailto:info@iit.tn">info@iit.tn</a> pour l&apos;IIT,{" "}
        <a href="mailto:info@isb.ens.tn">info@isb.ens.tn</a> pour l&apos;ISB.
      </p>

      <p><Link href="/">Retour à l&apos;accueil</Link></p>
    </article>
  );
}
