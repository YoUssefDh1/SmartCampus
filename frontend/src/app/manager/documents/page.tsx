"use client";

import RequireAccount from "@/components/auth/RequireAccount";
import BackLink from "@/components/manager/BackLink";
import { MANAGER_ROLES } from "@/lib/auth/roles";

const READ_ROLES = ["admin", ...MANAGER_ROLES, "direction"];

export default function DocumentsPage() {
  return (
    <RequireAccount roles={READ_ROLES}>
      <BackLink />
      <div className="page-intro">
        <h1>Documents officiels</h1>
        <p className="muted">Gérer les documents officiels des formations et leur synchronisation avec l'assistant.</p>
      </div>
    </RequireAccount>
  );
}
