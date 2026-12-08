"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api/errors";

type Tone = "success" | "info" | "warning" | "error";
export interface NoticeAction { label: string; onClick: () => void }
type Notice = { id: number; message: string; tone: Tone; action?: NoticeAction };

const variants: Record<Tone, { label: string; path: string; duration: number }> = {
  success: { label: "Confirmation", path: "m5 12 4 4L19 6", duration: 4000 },
  info: { label: "Information", path: "M12 11v5m0-8h.01", duration: 4000 },
  warning: { label: "Attention", path: "M12 7v6m0 3h.01", duration: 6000 },
  error: { label: "Erreur", path: "m8 8 8 8m0-8-8 8", duration: 6000 },
};

let publish: ((notice: Notice) => void) | undefined;
let nextId = 0;

export function notify(message: string, tone: Tone = "success", action?: NoticeAction) {
  publish?.({ id: ++nextId, message, tone, action });
}

/** Notification d'échec API : le même message que le bannier d'erreur, sans quitter la page. */
export function notifyError(error: unknown, fallback = "L'opération a échoué. Réessayez.") {
  notify(error instanceof ApiError ? error.userMessage : fallback, "error");
}

function SnackbarItem({ notice, onDismiss }: { notice: Notice; onDismiss: (id: number) => void }) {
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [closing, setClosing] = useState(false);
  const remaining = useRef(variants[notice.tone].duration);

  useEffect(() => {
    if (hovered || focused || closing) return;
    const start = performance.now();
    const timer = window.setTimeout(() => setClosing(true), remaining.current);
    return () => {
      window.clearTimeout(timer);
      remaining.current = Math.max(0, remaining.current - (performance.now() - start));
    };
  }, [hovered, focused, closing]);

  useEffect(() => {
    if (!closing) return;
    const duration = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 180;
    const timer = window.setTimeout(() => onDismiss(notice.id), duration);
    return () => window.clearTimeout(timer);
  }, [closing, notice.id, onDismiss]);

  const variant = variants[notice.tone];
  const paused = hovered || focused;
  return (
    <div
      className="snackbar"
      data-tone={notice.tone}
      data-paused={paused || undefined}
      data-closing={closing || undefined}
      onPointerEnter={(event) => { if (event.pointerType !== "touch") setHovered(true); }}
      onPointerLeave={() => setHovered(false)}
      onFocus={() => setFocused(true)}
      onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false); }}
    >
      <span className="snackbar-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d={variant.path} />
        </svg>
      </span>
      <div className="snackbar-copy">
        <strong>{variant.label}</strong>
        <p>{notice.message}</p>
      </div>
      <div className="snackbar-controls">
        {notice.action && (
          <button type="button" className="snackbar-action"
                  onClick={() => { notice.action!.onClick(); onDismiss(notice.id); }}>
            {notice.action.label}
          </button>
        )}
        <button type="button" className="snackbar-dismiss" onClick={() => setClosing(true)} aria-label="Fermer la notification">
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
            <path d="m6 6 12 12M18 6 6 18" />
          </svg>
        </button>
      </div>
      <span className="snackbar-progress" aria-hidden="true">
        <span style={{ animationDuration: `${variant.duration}ms` }} />
      </span>
    </div>
  );
}

export default function SnackbarHost() {
  const [queue, setQueue] = useState<Notice[]>([]);
  const notice = queue[0];
  const dismiss = useCallback((id: number) => setQueue((current) => current.filter((item) => item.id !== id)), []);

  useEffect(() => {
    publish = (item) => setQueue((current) => [
      // La même information ne se ressert pas : on met à jour le message déjà affiché.
      ...current.filter((other) => other.message !== item.message || other.tone !== item.tone),
      item,
    ]);
    return () => { publish = undefined; };
  }, []);

  return (
    <div className="snackbar-region">
      <div className="sr-only" role="status" aria-atomic="true">
        {notice && notice.tone !== "error" && <span key={notice.id}>{variants[notice.tone].label}. {notice.message}</span>}
      </div>
      <div className="sr-only" role="alert" aria-atomic="true">
        {notice?.tone === "error" && <span key={notice.id}>{notice.message}</span>}
      </div>
      {notice && <SnackbarItem key={notice.id} notice={notice} onDismiss={dismiss} />}
    </div>
  );
}
