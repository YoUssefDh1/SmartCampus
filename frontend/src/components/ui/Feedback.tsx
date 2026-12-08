"use client";
// Confirmations des écrans de gestion.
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

export function confirmAction(options: Omit<ConfirmRequest, "resolve">): Promise<boolean> {
  if (!showConfirm) {
    // Hors de l'espace de gestion (tests, autre page) : confirmation native en secours.
    return Promise.resolve(typeof window !== "undefined" && window.confirm(options.message));
  }
  const open = showConfirm;
  return new Promise((resolve) => open({ ...options, resolve }));
}

export default function FeedbackHost() {
  const [request, setRequest] = useState<ConfirmRequest | null>(null);

  useEffect(() => {
    showConfirm = setRequest;
    return () => { showConfirm = null; };
  }, []);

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
    </>
  );
}
