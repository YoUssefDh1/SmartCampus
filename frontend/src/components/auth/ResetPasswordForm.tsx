"use client";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import ErrorBanner from "@/components/ErrorBanner";
import { PASSWORD_MIN_LENGTH } from "@/components/auth/AuthForm";
import { ApiError } from "@/lib/api/errors";
import { authApi } from "@/lib/api/services";

/** Choix d'un nouveau mot de passe depuis le lien reçu par e-mail (valable une fois). */
export default function ResetPasswordForm({ token }: { token: string }) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  // Le lien est vérifié dès l'ouverture : pas de saisie pour découvrir ensuite qu'il a expiré.
  const [link, setLink] = useState<"checking" | "valid" | "invalid">(token ? "checking" : "invalid");

  useEffect(() => {
    if (!token) return;
    let active = true;
    authApi.checkPasswordReset(token)
      .then(() => { if (active) setLink("valid"); })
      .catch((caught) => {
        if (!active) return;
        // Une panne réseau ne dit rien du lien : on laisse le formulaire, l'envoi tranchera.
        setLink(caught instanceof ApiError && caught.code === "INVALID_RESET_TOKEN" ? "invalid" : "valid");
      });
    return () => { active = false; };
  }, [token]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (password.length < PASSWORD_MIN_LENGTH) {
      setFieldError(`${PASSWORD_MIN_LENGTH} caractères minimum.`);
      document.getElementById("reset-password")?.focus();
      return;
    }
    if (password !== confirm) {
      setFieldError("Les deux mots de passe ne sont pas identiques.");
      document.getElementById("reset-confirm")?.focus();
      return;
    }
    setFieldError(null);
    setBusy(true);
    setError(null);
    try {
      await authApi.confirmPasswordReset(token, password);
      setDone(true);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError(0, "UNKNOWN", "Une erreur est survenue. Réessayez."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="auth-page">
      <div className="auth-panel">
        <h1>Nouveau mot de passe</h1>
        {link === "checking" ? (
          <p className="muted" role="status">Vérification du lien…</p>
        ) : link === "invalid" || !token ? (
          <>
            <p className="muted">
              {token
                ? "Ce lien a expiré ou a déjà servi. Chaque lien ne fonctionne qu'une fois et pendant une durée limitée."
                : "Ce lien est incomplet. Ouvrez le lien reçu par e-mail, ou demandez-en un nouveau."}
            </p>
            <Link className="btn auth-submit" href="/login?forgot=1">Demander un nouveau lien</Link>
          </>
        ) : done ? (
          <>
            <p role="status">Votre mot de passe est changé. Vos autres sessions ont été fermées.</p>
            <Link className="btn auth-submit" href="/login">Se connecter</Link>
          </>
        ) : (
          <>
            <p className="muted">Choisissez un nouveau mot de passe pour votre compte.</p>
            {error && <ErrorBanner error={error} />}
            {error?.code === "INVALID_RESET_TOKEN" && (
              <p className="small"><Link href="/login">Demander un nouveau lien</Link> depuis la page de connexion.</p>
            )}
            <form className="auth-form" onSubmit={submit} noValidate>
              <label className="field">
                Nouveau mot de passe
                <input id="reset-password" type="password" autoComplete="new-password" value={password}
                       aria-describedby="reset-rule" onChange={(event) => { setPassword(event.target.value); setFieldError(null); }} />
                <span id="reset-rule" className="hint">{PASSWORD_MIN_LENGTH} caractères minimum.</span>
              </label>
              <label className="field">
                Confirmez le mot de passe
                <input id="reset-confirm" type="password" autoComplete="new-password" value={confirm}
                       aria-invalid={fieldError ? true : undefined} aria-describedby={fieldError ? "reset-error" : undefined}
                       onChange={(event) => { setConfirm(event.target.value); setFieldError(null); }} />
              </label>
              {fieldError && <p id="reset-error" className="field-error" role="alert">{fieldError}</p>}
              <button className="btn auth-submit" type="submit" disabled={busy}>
                {busy ? "Enregistrement…" : "Enregistrer le mot de passe"}
              </button>
            </form>
          </>
        )}
      </div>
    </section>
  );
}
