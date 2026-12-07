import Link from "next/link";

export default function NotFound() {
  return (
    <div className="status-page">
      <h1>Page introuvable</h1>
      <p>Cette adresse ne correspond à aucune page. Le lien est peut-être ancien ou incomplet.</p>
      <div className="hero-actions">
        <Link href="/" className="btn">Retour à l&apos;accueil</Link>
        <Link href="/programs" className="btn btn-secondary">Voir les formations</Link>
      </div>
    </div>
  );
}
