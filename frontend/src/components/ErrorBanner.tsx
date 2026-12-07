import { ApiError } from "@/lib/api/errors";

export default function ErrorBanner({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  const details = error.detailMessages;
  return (
    <div className="banner banner-error" role="alert">
      <div>
        <strong>{error.userMessage}</strong>
        {details.length > 0 && (
          <ul className="error-details">{details.map((d, i) => <li key={i}>{d}</li>)}</ul>
        )}
        {error.requestId && (
          <p className="error-tech">Référence à communiquer au support : {error.requestId}</p>
        )}
      </div>
      {onRetry && <button className="btn btn-light" onClick={onRetry}>Réessayer</button>}
    </div>
  );
}
