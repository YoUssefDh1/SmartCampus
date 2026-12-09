import RequireAccount from "@/components/auth/RequireAccount";
import EquivalenceReportsManager from "@/components/manager/EquivalenceReportsManager";
import { MANAGER_ROLES } from "@/lib/auth/roles";

export default function EquivalenceReportsPage() {
  return (
    <RequireAccount roles={["admin", ...MANAGER_ROLES]}>
      <EquivalenceReportsManager />
    </RequireAccount>
  );
}
