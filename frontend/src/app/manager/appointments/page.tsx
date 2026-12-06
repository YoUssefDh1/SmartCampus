import RequireAccount from "@/components/auth/RequireAccount";
import InterviewerAppointments from "@/components/manager/InterviewerAppointments";

export default function AppointmentsPage() {
  return (
    <RequireAccount roles={["interviewer"]}>
      <InterviewerAppointments />
    </RequireAccount>
  );
}
