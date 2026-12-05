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
        <details className="error-tech">
          <summary>Détails techniques</summary>
          {error.status ? `Code ${error.status} · ${error.code}` : error.code}
          {error.requestId ? ` · réf. ${error.requestId}` : ""}
        </details>
      </div>
      {onRetry && <button className="btn btn-light" onClick={onRetry}>Réessayer</button>}
    </div>
  );
}
