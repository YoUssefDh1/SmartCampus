import RequireAccount from "@/components/auth/RequireAccount";
import CandidateDossier from "@/components/candidate/CandidateDossier";

export default function CandidatePage() {
  return (
    <RequireAccount roles={["candidate"]}>
      <CandidateDossier />
    </RequireAccount>
  );
}
