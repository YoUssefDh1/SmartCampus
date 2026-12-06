"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import ErrorBanner from "@/components/ErrorBanner";
import { ApiError } from "@/lib/api/errors";
import { signIn, signUp } from "@/lib/auth/actions";
import { homeFor, safeNext, sessionStore } from "@/lib/auth/session";

// Même règle que le backend (PASSWORD_MIN_LENGTH).
export const PASSWORD_MIN_LENGTH = 8;

type Mode = "login" | "register";

function withNext(path: string, next: string | null): string {
  return next ? `${path}?next=${encodeURIComponent(next)}` : path;
}

export default function AuthForm({ mode, next: requestedNext }: { mode: Mode; next?: string }) {
  const router = useRouter();
  const next = safeNext(requestedNext);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const register = mode === "register";

  // Déjà connecté : inutile d'afficher le formulaire.
  useEffect(() => {
    const session = sessionStore.get();
    if (session) router.replace(next ?? homeFor(session.user.role));
  }, [next, router]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const user = register ? await signUp(fullName, email, password) : await signIn(email, password);
      router.replace(next ?? homeFor(user.role));
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError(0, "UNKNOWN", "Une erreur est survenue. Réessayez."));
      setPassword("");
      setBusy(false);
    }
  }

  return (
    <section className="auth-page">
      <div className="auth-panel">
        <h1>{register ? "Créer un compte candidat" : "Connexion"}</h1>
        <p className="muted">
          {register
            ? "Votre compte vous permet de déposer vos relevés de notes et de suivre votre candidature."
            : "Connectez-vous à votre espace candidat ou responsable."}
        </p>

        {error && <ErrorBanner error={error} />}

        <form className="auth-form" onSubmit={submit}>
          {register && (
            <label className="field">
              Prénom et nom
              <input
                name="name"
                autoComplete="name"
                required
                minLength={3}
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
              />
            </label>
          )}
          <label className="field">
            Adresse e-mail
            <input
              name="email"
              type="email"
              autoComplete="email"
              inputMode="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>
          <div className="field">
            <label htmlFor="auth-password">Mot de passe</label>
            <input
              id="auth-password"
              name="password"
              type="password"
              autoComplete={register ? "new-password" : "current-password"}
              required
              minLength={register ? PASSWORD_MIN_LENGTH : undefined}
              aria-describedby={register ? "password-rule" : undefined}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            {register && (
              <span id="password-rule" className="hint">{PASSWORD_MIN_LENGTH} caractères minimum.</span>
            )}
          </div>
          <button className="btn auth-submit" type="submit" disabled={busy}>
            {busy
              ? (register ? "Création du compte…" : "Connexion…")
              : (register ? "Créer mon compte" : "Se connecter")}
          </button>
        </form>

        <p className="auth-switch">
          {register ? "Vous avez déjà un compte ? " : "Pas encore de compte ? "}
          <Link href={withNext(register ? "/login" : "/register", next)}>
            {register ? "Se connecter" : "Créer un compte candidat"}
          </Link>
        </p>
      </div>
    </section>
  );
}
