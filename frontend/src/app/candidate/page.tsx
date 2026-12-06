import RequireAccount from "@/components/auth/RequireAccount";
import CandidateEquivalenceComparison from "@/components/candidate/CandidateEquivalenceComparison";
import CandidateAppointments from "@/components/candidate/CandidateAppointments";
import CandidateDocuments from "@/components/candidate/CandidateDocuments";
import CandidatePreregistration from "@/components/candidate/CandidatePreregistration";
import Section from "@/components/Section";

export default function CandidatePage() {
  return (
    <RequireAccount roles={["candidate"]}>
      <CandidateDocuments />
      <CandidateEquivalenceComparison />
      <CandidatePreregistration />
      <CandidateAppointments />
      <div className="grid">
        <Section title="Mon dossier" text="Informations personnelles et scolaires. API : /candidates/me" />
        <Section title="Mon profil d'orientation" text="Intérêts, niveau, objectifs construits par le chatbot. API : /candidates/me/profile" />
        <Section title="Mon QCM" text="QCM personnalisé avant l'entretien. API : /qcm" />
      </div>
    </RequireAccount>
  );
}
