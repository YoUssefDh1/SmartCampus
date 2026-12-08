"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useLayoutEffect, useState, type FormEvent } from "react";
import ErrorBanner from "@/components/ErrorBanner";
import { SchoolLogo } from "@/components/SchoolMark";
import { notify } from "@/components/ui/Snackbar";
import { ApiError } from "@/lib/api/errors";
import { signIn, signUp } from "@/lib/auth/actions";
import { authApi } from "@/lib/api/services";
import { landingFor, safeNext, sessionStore } from "@/lib/auth/session";
import { SCHOOLS } from "@/lib/schools";
import AccessLink from "./AccessLink";
import { commitAccessForm } from "./authNavigation";

// Même règle que le backend (PASSWORD_MIN_LENGTH).
export const PASSWORD_MIN_LENGTH = 8;

type Mode = "login" | "register";

function withNext(path: string, next: string | null): string {
  return next ? `${path}?next=${encodeURIComponent(next)}` : path;
}

/** Lien de réinitialisation envoyé par e-mail : la réponse est la même que le compte existe ou non. */
function ForgotPassword({ email: typed, open, onToggle }: { email: string; open: boolean; onToggle: (open: boolean) => void }) {
  const [email, setEmail] = useState(typed);
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const valid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());

  async function send() {
    if (!valid) return;
    setState("sending");
    try {
      await authApi.requestPasswordReset(email.trim());
      setState("sent");
    } catch {
      setState("error");
    }
  }

  return (
    <div className="auth-forgot">
      <button type="button" className="link-button" aria-expanded={open} aria-controls="auth-forgot-panel"
              onClick={() => { if (!open && !email) setEmail(typed); onToggle(!open); }}>
        Mot de passe oublié ?
      </button>
      {open && (
      <div id="auth-forgot-panel" className="auth-forgot-panel">
      {state === "sent" ? (
        <p role="status">
          Si un compte existe pour <strong>{email.trim()}</strong>, un lien pour choisir un nouveau mot de passe
          vient d&apos;y être envoyé. Pensez à regarder dans les courriers indésirables.
        </p>
      ) : (
        <div className="auth-forgot-form">
          <label className="field">
            Adresse e-mail du compte
            <input type="email" inputMode="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} />
          </label>
          <button className="btn btn-light" type="button" disabled={!valid || state === "sending"} onClick={() => void send()}>
            {state === "sending" ? "Envoi…" : "Recevoir un lien"}
          </button>
          {state === "error" && <p className="field-error" role="alert">L&apos;envoi a échoué. Réessayez dans un instant.</p>}
        </div>
      )}
      </div>
      )}
    </div>
  );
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
  const [forgotOpen, setForgotOpen] = useState(false);
  const register = mode === "register";

  useLayoutEffect(() => {
    commitAccessForm(register ? "/register" : "/login");
  }, [register]);

  // Arrivé depuis un lien de réinitialisation expiré : le formulaire de demande est déjà ouvert.
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("forgot") === "1") setForgotOpen(true);
  }, []);

  // Déjà connecté : inutile d'afficher le formulaire.
  useEffect(() => {
    const session = sessionStore.get();
    if (session) router.replace(landingFor(session.user.role, next));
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
      notify(register ? "Votre compte candidat a été créé." : "Connexion réussie.");
      router.replace(landingFor(user.role, next));
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError(0, "UNKNOWN", "Une erreur est survenue. Réessayez."));
      setPassword("");
      setBusy(false);
    }
  }

  // Le paramètre de retour reste le même dans les deux modes.
  const forDossier = !register && !!next?.startsWith("/candidate");

  return (
    <section className="auth-access" data-auth-mode={mode} aria-labelledby="auth-title">
      <aside className="auth-admission" aria-labelledby="auth-admission-title">
        <div className="auth-admission-logos">
          {SCHOOLS.map((school) => <SchoolLogo key={school.code} code={school.code} height={46} />)}
        </div>
        <h2 id="auth-admission-title">Votre parcours d’admission</h2>
        <ol className="auth-admission-steps" role="list">
          <li><span aria-hidden="true">1</span> Choisir une formation</li>
          <li><span aria-hidden="true">2</span> Déposer ses documents</li>
          <li><span aria-hidden="true">3</span> Suivre son dossier</li>
        </ol>
      </aside>
      <div className="auth-access-pane">
        <nav className="auth-modes" aria-label="Accès au compte">
          <span className="auth-mode-indicator" aria-hidden="true" />
          <AccessLink href={withNext("/login", next)} scroll={false} aria-current={!register ? "page" : undefined}>Connexion</AccessLink>
          <AccessLink href={withNext("/register", next)} scroll={false} aria-current={register ? "page" : undefined}>Créer un compte</AccessLink>
        </nav>
        <div className="auth-content">
          <div className="auth-intro">
            <h1 id="auth-title">{register ? "Créer votre compte candidat" : forDossier ? "Accéder à votre dossier" : "Accéder à votre espace"}</h1>
            <p className="muted">
              {register
                ? "Votre compte vous permet de déposer vos relevés de notes et de suivre votre candidature."
                : forDossier
                  ? "Connectez-vous pour reprendre votre candidature."
                  : "Connectez-vous à votre espace candidat ou responsable."}
            </p>
          </div>

          {error && (
            <ErrorBanner error={error} action={!register && error.code === "INVALID_CREDENTIALS" ? (
              <button type="button" className="link-button" onClick={() => { setForgotOpen(true); setError(null); }}>
                Mot de passe oublié ? Recevoir un lien pour en choisir un nouveau
              </button>
            ) : undefined} />
          )}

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
              {!register && <ForgotPassword email={email} open={forgotOpen} onToggle={setForgotOpen} />}
            </div>
            {register && (
              <p className="muted small auth-legal">
                Votre compte sert à suivre votre candidature. Ce que nous enregistrons et vos droits :{" "}
                <Link href="/confidentialite" target="_blank" className="inline-link">données personnelles</Link>.
              </p>
            )}
            <button className="btn auth-submit" type="submit" disabled={busy} aria-busy={busy || undefined}>
              {busy
                ? (register ? "Création du compte…" : "Connexion…")
                : (register ? "Créer mon compte" : "Se connecter")}
            </button>
          </form>
        </div>
      </div>
    </section>
  );
}
