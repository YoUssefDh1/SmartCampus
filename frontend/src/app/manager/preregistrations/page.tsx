import RequireAccount from "@/components/auth/RequireAccount";
import PreregistrationReviews from "@/components/manager/PreregistrationReviews";
import { MANAGER_ROLES } from "@/lib/auth/roles";

export default function PreregistrationReviewsPage() {
  return (
    <RequireAccount roles={["admin", ...MANAGER_ROLES, "direction", "advisor"]}>
      <PreregistrationReviews />
    </RequireAccount>
  );
}
