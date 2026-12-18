import RequireAccount from "@/components/auth/RequireAccount";
import AgentConfigManager from "@/components/manager/AgentConfigManager";
import { MANAGER_ROLES } from "@/lib/auth/roles";

export default function AgentConfigPage() {
  return (
    <RequireAccount roles={["admin", ...MANAGER_ROLES, "direction"]}>
      <AgentConfigManager />
    </RequireAccount>
  );
}
