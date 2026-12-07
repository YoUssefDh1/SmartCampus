// Où en est la demande : quatre étapes, la courante mise en avant.
import { TIMELINE } from "@/lib/candidate/status";
import type { PreregistrationStatus } from "@/types/api";

export default function RequestTimeline({ status }: { status: PreregistrationStatus }) {
  const reached = TIMELINE.map((step) => step.reached.includes(status));
  const current = reached.lastIndexOf(true);
  return (
    <ol className="request-timeline" aria-label="Avancement de la demande">
      {TIMELINE.map((step, index) => (
        <li key={step.key}
            className={index < current ? "is-done" : index === current ? "is-current" : undefined}
            aria-current={index === current ? "step" : undefined}>
          <span className="request-timeline-dot" aria-hidden="true" />
          <span>{step.label}</span>
        </li>
      ))}
    </ol>
  );
}
