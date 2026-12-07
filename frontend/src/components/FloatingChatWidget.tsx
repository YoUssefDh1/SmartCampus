"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import ChatBox from "./ChatBox";

const CHAT_ROUTE = "/chat";

export default function FloatingChatWidget() {
  const pathname = usePathname();
  const [isOpen, setIsOpen] = useState(false);
  const [hasOpened, setHasOpened] = useState(false);
  // Sur téléphone, le bouton s'efface quand on fait défiler vers le bas pour ne pas cacher le contenu.
  const [tucked, setTucked] = useState(false);
  // Au pied de page, le bouton s'efface : il ne cache plus les liens (contacts, données personnelles).
  const [atFooter, setAtFooter] = useState(false);
  const launcher = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLElement>(null);
  const wasOpen = useRef(false);
  const isChatPage = pathname === CHAT_ROUTE || pathname.startsWith(`${CHAT_ROUTE}/`);
  // Les écrans de gestion du personnel n'ont pas besoin de l'assistant des candidats.
  const isStaffPage = pathname === "/manager" || pathname.startsWith("/manager/");
  // L'accueil propose déjà l'assistant (bouton et exemples de questions) : pas de troisième entrée.
  const isHome = pathname === "/";
  // Pages de tâche (dossier, connexion) : le menu offre déjà l'assistant, et le bouton flottant
  // recouvrait les boutons d'envoi et les champs du formulaire.
  const isTaskPage = ["/candidate", "/login", "/register", "/reinitialiser"].some(
    (route) => pathname === route || pathname.startsWith(`${route}/`),
  );

  useEffect(() => {
    setIsOpen(false);
  }, [pathname]);

  useEffect(() => {
    let last = window.scrollY;
    function onScroll() {
      const y = window.scrollY;
      const atBottom = window.innerHeight + y >= document.documentElement.scrollHeight - 4;
      if (Math.abs(y - last) < 8 && !atBottom) return;
      setTucked(y > last && y > 80 && !atBottom);
      last = y;
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    const footer = document.querySelector(".site-footer");
    if (!footer || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(([entry]) => setAtFooter(entry.isIntersecting));
    observer.observe(footer);
    return () => observer.disconnect();
  }, [pathname]);

  useEffect(() => {
    if (isOpen) {
      panel.current?.querySelector<HTMLButtonElement>(".chat-close")?.focus();
    } else if (wasOpen.current && !isChatPage) {
      launcher.current?.focus();
    }
    wasOpen.current = isOpen;
  }, [isOpen, isChatPage]);

  useEffect(() => {
    if (!isOpen) return;

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setIsOpen(false);
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen]);

  if (isChatPage || isStaffPage || isHome || isTaskPage) return null;

  function toggleWidget() {
    if (!isOpen) setHasOpened(true);
    setIsOpen((open) => !open);
  }

  return (
    <>
      <section
        ref={panel}
        className="chat-widget-panel"
        id="smartcampus-chat-panel"
        aria-label="Assistant d’orientation"
        role="region"
        hidden={!isOpen}
      >
        {hasOpened && <ChatBox onClose={() => setIsOpen(false)} focusInput={isOpen} />}
      </section>
      <button
        ref={launcher}
        type="button"
        className={`chat-widget-launcher${isOpen ? " chat-widget-launcher-open" : ""}${tucked && !isOpen ? " chat-widget-launcher-tucked" : ""}${atFooter && !isOpen ? " chat-widget-launcher-away" : ""}`}
        title={isOpen ? undefined : "Assistant d’orientation"}
        aria-label={isOpen ? "Fermer l’assistant d’orientation" : "Ouvrir l’assistant d’orientation"}
        aria-controls="smartcampus-chat-panel"
        aria-expanded={isOpen}
        onClick={toggleWidget}
      >
        {isOpen ? (
          <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
            <path d="m5 5 10 10M15 5 5 15" />
          </svg>
        ) : (
          <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
            <path d="M17 9.5a6.5 6.5 0 0 1-6.5 6.5H6l-3 1.7v-4.2A6.5 6.5 0 1 1 17 9.5Z" />
            <path d="M6.5 9.5h7M6.5 7h4" />
          </svg>
        )}
        <span className="chat-widget-launcher-label">{isOpen ? "Fermer" : "Assistant"}</span>
      </button>
    </>
  );
}
