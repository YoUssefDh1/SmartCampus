import RequireAccount from "@/components/auth/RequireAccount";
import CandidateEquivalenceComparison from "@/components/candidate/CandidateEquivalenceComparison";
import CandidateDocuments from "@/components/candidate/CandidateDocuments";
import Section from "@/components/Section";

export default function CandidatePage() {
  return (
    <RequireAccount roles={["candidate"]}>
      <CandidateDocuments />
      <CandidateEquivalenceComparison />
      <div className="grid">
        <Section title="Mon dossier" text="Informations personnelles et scolaires. API : /candidates/me" />
        <Section title="Mon profil d'orientation" text="Intérêts, niveau, objectifs construits par le chatbot. API : /candidates/me/profile" />
        <Section title="Ma préinscription" text="Création et suivi. API : /preregistrations" />
        <Section title="Mon QCM" text="QCM personnalisé avant l'entretien. API : /qcm" />
        <Section title="Mon rendez-vous" text="Entretien, confirmations et rappels. API : /appointments" />
      </div>
    </RequireAccount>
  );
}
