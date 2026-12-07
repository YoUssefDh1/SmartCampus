"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import Modal from "@/components/ui/Modal";
import { ApiError } from "@/lib/api/errors";
import { authApi } from "@/lib/api/services";
import { sessionStore } from "@/lib/auth/session";
import { useSession } from "@/lib/auth/useSession";

/** Droit à l'effacement : un candidat connecté supprime son compte et tout ce qui s'y rattache. */
export default function AccountDeletion() {
  const session = useSession();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (session?.user.role !== "candidate") {
    return (
      <p>
        Pour supprimer votre compte candidat,{" "}
        <a className="inline-link" href="/login?next=%2Fconfidentialite">connectez-vous</a> puis revenez sur
        cette page. Pour toute autre demande, écrivez à l&apos;établissement concerné.
      </p>
    );
  }

  async function remove() {
    setBusy(true);
    setError(null);
    try {
      await authApi.deleteAccount(password);
      sessionStore.clear();
      router.replace("/");
    } catch (caught) {
      setError(caught instanceof ApiError && caught.code === "INVALID_CREDENTIALS"
        ? "Mot de passe incorrect."
        : "La suppression a échoué. Réessayez.");
      setBusy(false);
    }
  }

  return (
    <>
      <button className="btn btn-light" type="button" onClick={() => setOpen(true)}>Supprimer mon compte</button>
      {open && (
        <Modal title="Supprimer votre compte ?" onClose={() => setOpen(false)} closeOnBackdrop={false}>
          <p>
            Votre compte, vos documents, vos demandes, vos entretiens et vos conversations seront effacés
            définitivement. L&apos;établissement ne pourra plus étudier votre candidature.
          </p>
          <label className="field">
            Confirmez avec votre mot de passe
            <input type="password" autoComplete="current-password" value={password}
                   aria-invalid={error ? true : undefined} aria-describedby={error ? "delete-error" : undefined}
                   onChange={(event) => { setPassword(event.target.value); setError(null); }} />
          </label>
          {error && <p id="delete-error" className="field-error" role="alert">{error}</p>}
          <div className="modal-actions">
            <button className="btn btn-light" type="button" onClick={() => setOpen(false)}>Garder mon compte</button>
            <button className="btn btn-danger" type="button" disabled={!password || busy} onClick={() => void remove()}>
              {busy ? "Suppression…" : "Supprimer définitivement"}
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
