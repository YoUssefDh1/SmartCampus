export default function Pagination({ page, size, total, onChange, showCount = true }: {
  page: number; size: number; total: number; onChange: (page: number) => void;
  /** false quand la page annonce déjà le nombre de résultats au-dessus de la liste. */
  showCount?: boolean;
}) {
  const pages = Math.max(1, Math.ceil(total / size));
  if (!showCount && pages <= 1) return null;
  return (
    <div className="pagination">
      {showCount ? <span className="muted small">{total} résultat{total > 1 ? "s" : ""}</span> : <span />}
      {pages > 1 && (
        <div className="row">
          <button className="btn btn-light btn-sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>‹ Précédent</button>
          <span className="small">Page {page} / {pages}</span>
          <button className="btn btn-light btn-sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>Suivant ›</button>
        </div>
      )}
    </div>
  );
}
