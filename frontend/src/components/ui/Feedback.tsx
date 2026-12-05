"use client";
// Confirmations et notifications des écrans de gestion, appelables depuis n'importe quel
// gestionnaire : `await confirmAction(...)` et `notify(...)`. <FeedbackHost /> les affiche.
import { useEffect, useState } from "react";
import Modal from "./Modal";

interface ConfirmRequest {
  title: string;
  message: string;
  confirmLabel: string;
  danger?: boolean;
  resolve: (ok: boolean) => void;
}

let showConfirm: ((request: ConfirmRequest) => void) | null = null;
let showNotice: ((message: string) => void) | null = null;

export function confirmAction(options: Omit<ConfirmRequest, "resolve">): Promise<boolean> {
  if (!showConfirm) {
    // Hors de l'espace de gestion (tests, autre page) : confirmation native en secours.
    return Promise.resolve(typeof window !== "undefined" && window.confirm(options.message));
  }
  const open = showConfirm;
  return new Promise((resolve) => open({ ...options, resolve }));
}

export function notify(message: string) {
  showNotice?.(message);
}

export default function FeedbackHost() {
  const [request, setRequest] = useState<ConfirmRequest | null>(null);
  const [notice, setNotice] = useState<{ id: number; message: string } | null>(null);

  useEffect(() => {
    showConfirm = setRequest;
    showNotice = (message) => setNotice({ id: Date.now(), message });
    return () => { showConfirm = null; showNotice = null; };
  }, []);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(null), 3500);
    return () => clearTimeout(timer);
  }, [notice]);

  function answer(ok: boolean) {
    request?.resolve(ok);
    setRequest(null);
  }

  return (
    <>
      {request && (
        <Modal title={request.title} onClose={() => answer(false)}>
          <p className="confirm-message">{request.message}</p>
          <div className="form-actions">
            <button type="button" className="btn btn-light" onClick={() => answer(false)}>Annuler</button>
            <button type="button" className={`btn ${request.danger ? "btn-danger" : ""}`} onClick={() => answer(true)}>
              {request.confirmLabel}
            </button>
          </div>
        </Modal>
      )}
      <div className="notice-region" role="status" aria-live="polite">
        {notice && <div className="notice" key={notice.id}>{notice.message}</div>}
      </div>
    </>
  );
}
