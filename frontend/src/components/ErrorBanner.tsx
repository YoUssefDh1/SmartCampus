import { ApiError } from "@/lib/api/errors";
import Banner from "@/components/ui/Banner";

export default function ErrorBanner({ error, onRetry, action }: {
  error: ApiError; onRetry?: () => void;
  /** Piste de sortie propre à l'erreur (par exemple « Mot de passe oublié ? »). */
  action?: React.ReactNode;
}) {
  const details = error.detailMessages;
  return (
    <Banner status="error" action={onRetry && <button className="btn btn-light" onClick={onRetry}>Réessayer</button>}>
      <div>
        <strong>{error.userMessage}</strong>
        {details.length > 0 && (
          <ul className="error-details">{details.map((d, i) => <li key={i}>{d}</li>)}</ul>
        )}
        {action && <p className="error-action">{action}</p>}
        {error.showsSupportReference && (
          <p className="error-tech">Référence à communiquer au support : {error.requestId}</p>
        )}
      </div>
    </Banner>
  );
}
