import { ApiError } from "@/lib/api/errors";

export default function ErrorBanner({ error, onRetry, action }: {
  error: ApiError; onRetry?: () => void;
  /** Piste de sortie propre à l'erreur (par exemple « Mot de passe oublié ? »). */
  action?: React.ReactNode;
}) {
  const details = error.detailMessages;
  return (
    <div className="banner banner-error" role="alert">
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
      {onRetry && <button className="btn btn-light" onClick={onRetry}>Réessayer</button>}
    </div>
  );
}
