import RequireAccount from "@/components/auth/RequireAccount";
import EquivalenceReportsManager from "@/components/manager/EquivalenceReportsManager";

export default function EquivalenceReportsPage() {
  return (
    <RequireAccount roles={["admin", "iit_manager", "isb_manager"]}>
      <EquivalenceReportsManager />
    </RequireAccount>
  );
}
