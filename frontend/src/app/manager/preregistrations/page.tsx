import RequireAccount from "@/components/auth/RequireAccount";
import PreregistrationReviews from "@/components/manager/PreregistrationReviews";

export default function PreregistrationReviewsPage() {
  return (
    <RequireAccount roles={["admin", "iit_manager", "isb_manager", "direction", "advisor"]}>
      <PreregistrationReviews />
    </RequireAccount>
  );
}
