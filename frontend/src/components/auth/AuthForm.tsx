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
  const [fieldErrors, setFieldErrors] = useState<{ name?: string; email?: string; password?: string }>({});
  const register = mode === "register";

  // Déjà connecté : inutile d'afficher le formulaire.
  useEffect(() => {
    const session = sessionStore.get();
    if (session) router.replace(next ?? homeFor(session.user.role));
  }, [next, router]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // Erreurs sous chaque champ (et focus sur la première) plutôt que les bulles du navigateur.
    const errors: typeof fieldErrors = {};
    if (register && fullName.trim().length < 3) errors.name = "Indiquez votre prénom et votre nom.";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) errors.email = "Saisissez une adresse e-mail valide, par exemple nom@exemple.com.";
    if (!password) errors.password = "Saisissez votre mot de passe.";
    else if (register && password.length < PASSWORD_MIN_LENGTH) errors.password = `${PASSWORD_MIN_LENGTH} caractères minimum.`;
    setFieldErrors(errors);
    const first = (["name", "email", "password"] as const).find((key) => errors[key]);
    if (first) {
      document.getElementById(`auth-${first}`)?.focus();
      return;
    }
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

  // Arrivé ici depuis l'espace candidat : on dit pourquoi, et on offre la création de compte à égalité.
  const forDossier = !register && !!next?.startsWith("/candidate");

  return (
    <section className="auth-page">
      <div className="auth-panel">
        <h1>{register ? "Créer un compte candidat" : forDossier ? "Accédez à votre dossier" : "Connexion"}</h1>
        <p className="muted">
          {register
            ? "Votre compte vous permet de déposer vos relevés de notes et de suivre votre candidature."
            : forDossier
              ? "Connectez-vous pour reprendre votre candidature. Première visite ? Créez votre compte en une minute."
              : "Connectez-vous à votre espace candidat ou responsable."}
        </p>

        {error && <ErrorBanner error={error} />}

        <form className="auth-form" onSubmit={submit} noValidate>
          {register && (
            <label className="field">
              Prénom et nom
              <input
                id="auth-name"
                name="name"
                autoComplete="name"
                required
                minLength={3}
                aria-invalid={fieldErrors.name ? true : undefined}
                aria-describedby={fieldErrors.name ? "auth-name-error" : undefined}
                value={fullName}
                onChange={(event) => { setFullName(event.target.value); setFieldErrors(({ name: _, ...rest }) => rest); }}
              />
              {fieldErrors.name && <span id="auth-name-error" className="field-error">{fieldErrors.name}</span>}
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
              id="auth-email"
              aria-invalid={fieldErrors.email ? true : undefined}
              aria-describedby={fieldErrors.email ? "auth-email-error" : undefined}
              value={email}
              onChange={(event) => { setEmail(event.target.value); setFieldErrors(({ email: _, ...rest }) => rest); }}
            />
            {fieldErrors.email && <span id="auth-email-error" className="field-error">{fieldErrors.email}</span>}
          </label>
          <div className="field">
            <label htmlFor="auth-password">Mot de passe</label>
            <input
              id="auth-password"
              aria-invalid={fieldErrors.password ? true : undefined}
              name="password"
              type="password"
              autoComplete={register ? "new-password" : "current-password"}
              required
              minLength={register ? PASSWORD_MIN_LENGTH : undefined}
              aria-describedby={[fieldErrors.password && "auth-password-error", register && "password-rule"].filter(Boolean).join(" ") || undefined}
              value={password}
              onChange={(event) => { setPassword(event.target.value); setFieldErrors(({ password: _, ...rest }) => rest); }}
            />
            {fieldErrors.password && <span id="auth-password-error" className="field-error">{fieldErrors.password}</span>}
            {register && (
              <span id="password-rule" className="hint">{PASSWORD_MIN_LENGTH} caractères minimum.</span>
            )}
            {!register && (
              <details className="auth-forgot">
                <summary>Mot de passe oublié ?</summary>
                <p>
                  Écrivez à l&apos;établissement depuis l&apos;adresse de votre compte :{" "}
                  <a href="mailto:info@iit.tn">info@iit.tn</a> (IIT) ou{" "}
                  <a href="mailto:info@isb.ens.tn">info@isb.ens.tn</a> (ISB). Il réinitialisera votre accès.
                </p>
              </details>
            )}
          </div>
          <button className="btn auth-submit" type="submit" disabled={busy}>
            {busy
              ? (register ? "Création du compte…" : "Connexion…")
              : (register ? "Créer mon compte" : "Se connecter")}
          </button>
        </form>

        {forDossier ? (
          <div className="auth-switch">
            <Link href={withNext("/register", next)} className="btn btn-secondary auth-submit">
              Créer un compte candidat
            </Link>
          </div>
        ) : (
          <p className="auth-switch">
            {register ? "Vous avez déjà un compte ? " : "Pas encore de compte ? "}
            <Link href={withNext(register ? "/login" : "/register", next)}>
              {register ? "Se connecter" : "Créer un compte candidat"}
            </Link>
          </p>
        )}
      </div>
    </section>
  );
}
