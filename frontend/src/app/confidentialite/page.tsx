import type { Metadata } from "next";
import Link from "next/link";
import AccountDeletion from "@/components/auth/AccountDeletion";
import { SCHOOLS, schoolsSentence } from "@/lib/schools";

export const metadata: Metadata = { title: "Données personnelles" };

export default function PrivacyPage() {
  return (
    <article className="prose legal">
      <h1>Vos données personnelles</h1>
      <p>
        SmartCampus vous aide à vous orienter et à déposer une préinscription auprès d&apos;un des
        établissements du campus : {schoolsSentence()}. Cette page explique quelles informations sont
        enregistrées et à quoi elles servent.
      </p>

      <h2>Ce que nous enregistrons</h2>
      <ul>
        <li><strong>Votre compte</strong> : nom, adresse e-mail et mot de passe (jamais stocké en clair).</li>
        <li><strong>Votre préinscription</strong> : formation choisie, année, téléphone, niveau actuel et moyenne déclarée.</li>
        <li><strong>Vos documents</strong> : relevés de notes et descriptifs de matières, avec les matières qui en sont lues.</li>
        <li><strong>Vos pré-analyses</strong> : les comparaisons entre vos matières et un programme officiel.</li>
        <li><strong>Vos entretiens</strong> : créneaux réservés, confirmés ou annulés.</li>
        <li><strong>Vos conversations avec l&apos;assistant</strong>, pour que vous puissiez les reprendre.</li>
      </ul>

      <h2>Qui les traite</h2>
      <p>
        L&apos;établissement auquel vous adressez votre demande. Seul son personnel les consulte :
        responsables académiques, chargés d&apos;entretiens et direction. Le responsable d&apos;un établissement
        ne voit pas les demandes adressées aux autres.
      </p>

      <h2>À quoi elles servent</h2>
      <p>
        Uniquement à étudier votre candidature et à vous répondre. Elles ne sont ni vendues ni utilisées à des
        fins publicitaires. L&apos;assistant ne prend aucune décision : elle revient toujours à une personne de
        l&apos;établissement.
      </p>

      <h2>Combien de temps</h2>
      <ul>
        <li>Les conversations d&apos;un visiteur sans compte sont effacées après 24 heures.</li>
        <li>Les informations de votre compte sont gardées tant que le compte existe ; vous pouvez le supprimer à tout moment.</li>
        <li>Un journal des actions du personnel (qui a consulté ou décidé quoi) est conservé pour la sécurité des dossiers.</li>
      </ul>

      <h2>Votre accord</h2>
      <p>
        Le traitement de votre préinscription repose sur l&apos;accord que vous donnez en cochant la case
        prévue au moment de l&apos;envoi. Sans cet accord, la demande n&apos;est pas transmise.
      </p>

      <h2>Vos droits</h2>
      <p>
        La loi organique n° 2004-63 du 27 juillet 2004 sur la protection des données à caractère personnel
        vous permet d&apos;accéder à vos informations, de les faire corriger et de vous opposer à leur
        traitement. Écrivez à l&apos;établissement concerné :
      </p>
      <ul>
        {SCHOOLS.map((school) => (
          <li key={school.code}>
            {school.name} ({school.code}) :{" "}
            {school.email ? <a href={`mailto:${school.email}`}>{school.email}</a>
              : school.website ? <a href={school.website} rel="noopener noreferrer" target="_blank">
                  {school.website.replace(/^https?:\/\//, "")}</a>
              : "par l'intermédiaire de son service des admissions"}
          </li>
        ))}
      </ul>
      <p>
        Vous pouvez aussi saisir l&apos;Instance nationale de protection des données personnelles (INPDP).
      </p>
      <p>
        Vous pouvez supprimer vos documents un par un depuis votre dossier, retirer une demande tant
        qu&apos;aucune décision n&apos;est prise, ou supprimer tout votre compte.
      </p>
      <AccountDeletion />

      <p><Link href="/">Retour à l&apos;accueil</Link></p>
    </article>
  );
}
