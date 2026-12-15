"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import ChatMarkdown from "./ChatMarkdown";
import { authApi, chatApi } from "@/lib/api/services";
import { ApiError } from "@/lib/api/errors";
import { chatSessionStore } from "@/lib/api/chatSession";
import { tokenStore } from "@/lib/api/token";
import { sessionStore } from "@/lib/auth/session";
import type { ChatSource } from "@/types/api";

// « notice » : information neutre (réponse interrompue), distincte d'une vraie erreur du service.
type MessageRole = "user" | "assistant" | "error" | "notice";
interface Msg {
  id: string;
  role: MessageRole;
  text: string;
  sources?: ChatSource[];
  retryMessage?: string;
  retryHistory?: boolean;
  /** Message arrivé pendant cette visite (pas restauré depuis l'historique) : lui seul s'anime. */
  fresh?: boolean;
}

// Limite du backend (MAX_MESSAGE_LENGTH).
export const MAX_MESSAGE_LENGTH = 2000;
const COUNTER_FROM = 1700;
const LOW_REMAINING = 3;

const WELCOME_MESSAGE =
  "Bonjour ! Je réponds à vos questions sur les formations des établissements : admission, frais, "
  + "programmes, débouchés. Écrivez en français, en anglais, en tunisien ou en arabizi.";

function isCandidateSession(): boolean {
  return sessionStore.get()?.user.role === "candidate";
}

const STARTERS = [
  "Quels sont les frais du génie informatique à l'IIT\u00a0?",
  "Chnowa chourout el admission fel ISB\u00a0?",
  "What languages do I need for the ISB MBA?",
];

function welcome(): Msg {
  const nextStep = isCandidateSession()
    ? " Je peux aussi vous accompagner pour préparer une préinscription ou réserver un rendez-vous."
    : " Connectez-vous comme candidat pour préparer une préinscription ou réserver un rendez-vous.";
  return { id: "welcome", role: "assistant", text: WELCOME_MESSAGE + nextStep };
}

function isRetryable(error: unknown): boolean {
  if (error instanceof ApiError && error.code === "GUEST_QUOTA_EXCEEDED") return false;
  return !(error instanceof ApiError) || error.status === 0 || error.status === 408
    || error.status === 429 || error.status >= 500;
}

function describe(error: unknown): string {
  return error instanceof ApiError ? error.userMessage : "Une erreur est survenue. Réessayez.";
}

/**
 * Sources citées dans la réponse ([1], [2]…), avec leur numéro d'origine. Les autres documents
 * consultés ne sont pas présentés comme des sources : ils restent dans « Documents consultés ».
 */
function splitSources(text: string, sources: ChatSource[]) {
  const all = sources.map((source, index) => ({ source, number: index + 1 }));
  const cited = new Set([...text.matchAll(/\[(\d{1,2})\]/g)].map((match) => Number(match[1])));
  return { cited: all.filter((item) => cited.has(item.number)), consulted: all.filter((item) => !cited.has(item.number)) };
}

function SourceItem({ source, number }: { source: ChatSource; number: number }) {
  return (
    <li value={number}>
      {/^https?:\/\//.test(source.origin)
        ? <a href={source.origin} target="_blank" rel="noopener noreferrer">{sourceLabel(source)}</a>
        : sourceLabel(source)}
    </li>
  );
}

function sourceLabel(source: ChatSource): string {
  return source.page ? `${source.title}, p. ${source.page}` : source.title;
}

export default function ChatBox({
  onClose,
  focusInput = false,
  initialDraft = "",
}: {
  onClose?: () => void;
  focusInput?: boolean;
  initialDraft?: string;
} = {}) {
  const [messages, setMessages] = useState<Msg[]>([welcome()]);
  const [input, setInput] = useState(initialDraft.slice(0, MAX_MESSAGE_LENGTH));
  const [sending, setSending] = useState(false);
  const [restoring, setRestoring] = useState(true);
  const [remaining, setRemaining] = useState<number | null>(null);
  const [quotaReached, setQuotaReached] = useState(false);
  const sessionId = useRef<string | undefined>(undefined);
  const messageEnd = useRef<HTMLDivElement>(null);
  const inputElement = useRef<HTMLTextAreaElement>(null);
  const messageCounter = useRef(0);
  const restoreAttempt = useRef(0);
  // Vrai après « Nouvelle conversation » jusqu'au premier message envoyé : le backend
  // ouvre alors une conversation vide au lieu de reprendre l'ancienne.
  const startFresh = useRef(false);

  function createMessage(role: MessageRole, text: string, extra: Partial<Msg> = {}): Msg {
    messageCounter.current += 1;
    return { id: `message-${messageCounter.current}`, role, text, fresh: true, ...extra };
  }

  async function restoreHistory() {
    const attempt = ++restoreAttempt.current;
    setRestoring(true);
    setMessages((current) => current.filter((message) => !message.retryHistory));

    try {
      if (!tokenStore.get() && !isCandidateSession()) {
        chatSessionStore.clear();
        sessionId.current = undefined;
        return;
      }

      if (chatSessionStore.isFresh()) {
        // Nouvelle conversation demandée avant le rechargement : on ne rouvre pas l'ancienne.
        startFresh.current = true;
        sessionId.current = undefined;
        setMessages([welcome()]);
        return;
      }
      let id = chatSessionStore.get();
      if (!id) {
        const sessions = await chatApi.sessions();
        id = sessions.items.find((session) => session.status === "active")?.id ?? null;
      }
      if (attempt !== restoreAttempt.current) return;
      if (!id) return;

      const history = await chatApi.history(id);
      if (attempt !== restoreAttempt.current) return;

      sessionId.current = history.id;
      chatSessionStore.set(history.id);
      const restored = history.messages.flatMap((message): Msg[] =>
        message.role === "system"
          ? []
          : [{ id: message.id, role: message.role, text: message.content, sources: message.sources ?? undefined }],
      );
      // Dernière question restée sans réponse : la page a été rechargée ou quittée avant la fin de la
      // réponse. Ce n'est pas une panne : on le dit sobrement et on propose de la renvoyer.
      const last = restored[restored.length - 1];
      if (last?.role === "user") {
        restored.push(createMessage("notice",
          "La réponse à cette question a été interrompue : la page a été rechargée ou quittée avant la fin.",
          { retryMessage: last.text }));
      }
      setMessages(restored.length ? restored : [welcome()]);
    } catch (error) {
      if (attempt !== restoreAttempt.current) return;
      if (error instanceof ApiError && [401, 403, 404].includes(error.status)) {
        // Session visiteur expirée ou conversation supprimée (ex. retour le lendemain) :
        // ce n'est pas une erreur pour le visiteur, on repart d'une conversation neuve.
        tokenStore.clear();
        chatSessionStore.clear();
        sessionId.current = undefined;
        setMessages([welcome()]);
        return;
      }
      const errorMessage = createMessage("error", `Impossible de restaurer la conversation. ${describe(error)}`, {
        retryHistory: isRetryable(error),
      });
      setMessages((current) => [...current, errorMessage]);
    } finally {
      if (attempt === restoreAttempt.current) setRestoring(false);
    }
  }

  useEffect(() => {
    void restoreHistory();
    return () => { restoreAttempt.current += 1; };
  }, []);

  useEffect(() => {
    const reduceMotion = typeof window.matchMedia === "function"
      && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const behavior = reduceMotion ? "auto" : "smooth";
    messageEnd.current?.scrollIntoView?.({ behavior, block: "end" });
  }, [messages, sending, restoring, quotaReached]);

  useEffect(() => {
    if (focusInput && !restoring && document.activeElement?.classList.contains("chat-close")) {
      inputElement.current?.focus();
    }
  }, [focusInput, restoring]);

  // La zone de saisie grandit avec le texte (jusqu'à la hauteur maximale fixée en CSS).
  useEffect(() => {
    const element = inputElement.current;
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${element.scrollHeight}px`;
  }, [input]);

  async function send(text = input.trim(), appendUserMessage = true) {
    if (!text || sending || restoring || quotaReached) return;
    // L'exemple cliqué disparaît et « Envoyer » se désactive : sans ceci, le focus retombe sur la
    // page, ce qui relance l'animation d'entrée de toute la page pendant l'envoi.
    if (document.activeElement !== inputElement.current) inputElement.current?.focus({ preventScroll: true });
    setInput("");
    setSending(true);
    if (appendUserMessage) {
      const userMessage = createMessage("user", text);
      setMessages((current) => [...current, userMessage]);
    }

    try {
      if (!tokenStore.get() && !isCandidateSession()) {
        const guest = await authApi.guest();
        tokenStore.set(guest.access_token);
        chatSessionStore.clear();
        sessionId.current = undefined;
      }
      const response = await chatApi.sendMessage({
        session_id: sessionId.current,
        message: text,
        ...(startFresh.current ? { new_conversation: true } : {}),
      });
      startFresh.current = false;
      sessionId.current = response.session_id;
      chatSessionStore.set(response.session_id);
      if (typeof response.messages_remaining === "number") setRemaining(response.messages_remaining);
      const assistantMessage = createMessage("assistant", response.reply, { sources: response.sources });
      setMessages((current) => [...current, assistantMessage]);
    } catch (error) {
      if (error instanceof ApiError && error.code === "GUEST_QUOTA_EXCEEDED") {
        setQuotaReached(true);
        setRemaining(0);
        return;
      }
      const errorMessage = createMessage("error", describe(error), {
        retryMessage: isRetryable(error) ? text : undefined,
      });
      setMessages((current) => [...current, errorMessage]);
    } finally {
      setSending(false);
      inputElement.current?.focus({ preventScroll: true });
    }
  }

  // Une entrée ne joue qu'une fois : sans cela, rouvrir le widget (panneau caché puis réaffiché)
  // rejouerait l'arrivée de tous les messages de la visite.
  function settleEntrance(message: Msg, animationName: string) {
    const last = message.role === "assistant" && message.sources?.length ? "chat-evidence-in"
      : message.role === "assistant" ? "chat-reply-in"
      : message.role === "user" ? "chat-send-in" : "panel-in";
    if (!message.fresh || animationName !== last) return;
    setMessages((current) => current.map((item) => (item.id === message.id ? { ...item, fresh: false } : item)));
  }

  function retryMessage(message: Msg) {
    if (!message.retryMessage) return;
    setMessages((current) => current.filter((item) => item.id !== message.id));
    void send(message.retryMessage, false);
  }

  function startNewConversation() {
    restoreAttempt.current += 1;
    startFresh.current = true;
    chatSessionStore.startFresh();
    sessionId.current = undefined;
    setMessages([welcome()]);
    setInput("");
    setRestoring(false);
    inputElement.current?.focus();
  }

  const hasConversation = messages.some((message) => message.role === "user");
  const showStarters = !hasConversation && !restoring && !quotaReached;
  const length = input.length;
  const busy = sending || restoring;

  return (
    <div className="chat">
      <div className="chat-topbar">
        <div className="chat-topbar-copy">
          {/* Sur la page /chat, le titre est déjà celui de la page. */}
          {onClose && <strong>Assistant d&apos;orientation</strong>}
          <span>
            {remaining != null && !quotaReached
              ? <span className={remaining <= LOW_REMAINING ? "chat-quota chat-quota-low" : "chat-quota"}>
                  {remaining} message{remaining > 1 ? "s" : ""} restant{remaining > 1 ? "s" : ""}
                </span>
              : "Réponses fondées sur les documents officiels"}
          </span>
        </div>
        {hasConversation && (
          <button className="chat-new" type="button" onClick={startNewConversation} disabled={sending}>
            Nouvelle conversation
          </button>
        )}
        {onClose && (
          <button className="chat-close" type="button" aria-label="Fermer l’assistant" onClick={onClose}>
            <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
              <path d="m5 5 10 10M15 5 5 15" />
            </svg>
          </button>
        )}
      </div>
      <div
        className="chat-messages"
        role="log"
        aria-label="Historique de la conversation"
        aria-live="polite"
        aria-relevant="additions text"
      >
        {messages.map((message) => (
          <div className={`bubble bubble-${message.role}`} key={message.id} role={message.role === "error" ? "alert" : undefined}
               data-fresh={message.fresh ? "" : undefined}
               onAnimationEnd={(event) => settleEntrance(message, event.animationName)}>
            {message.role === "assistant"
              ? <ChatMarkdown text={message.text} sourceCount={message.sources?.length ?? 0} />
              : <div className="bubble-text" dir="auto">{message.text}</div>}
            {message.role === "assistant" && message.sources && message.sources.length > 0 && (() => {
              const { cited, consulted } = splitSources(message.text, message.sources);
              return (
                <div className="bubble-sources">
                  {cited.length > 0 && (
                    <>
                      <span className="bubble-sources-label">Sources</span>
                      <ol>{cited.map((item) => <SourceItem key={`${item.source.source_id}-${item.number}`} {...item} />)}</ol>
                    </>
                  )}
                  {consulted.length > 0 && (
                    <details className="bubble-consulted">
                      <summary>Documents consultés ({consulted.length})</summary>
                      <ol>{consulted.map((item) => <SourceItem key={`${item.source.source_id}-${item.number}`} {...item} />)}</ol>
                    </details>
                  )}
                </div>
              );
            })()}
            {message.retryMessage && (
              <button className="btn btn-light btn-sm retry-button" onClick={() => retryMessage(message)}>
                {message.role === "notice" ? "Reposer la question" : "Réessayer"}
              </button>
            )}
            {message.retryHistory && (
              <button className="btn btn-light btn-sm retry-button" onClick={() => void restoreHistory()}>
                Réessayer
              </button>
            )}
          </div>
        ))}
        {showStarters && (
          <div className="chat-starters" aria-label="Exemples de questions">
            {STARTERS.map((question) => (
              <button key={question} type="button" className="chat-starter" dir="auto" onClick={() => void send(question)}>
                {question}
              </button>
            ))}
          </div>
        )}
        {quotaReached && (
          <div className="chat-quota-card" role="status">
            <strong>Vous avez utilisé tous les messages gratuits de cette session.</strong>
            <p>
              Votre conversation reste affichée ici pendant 24 heures. Les fiches des formations
              donnent les conditions d&apos;admission, les frais et les programmes officiels.
            </p>
            <Link href="/programs" className="btn btn-sm">Consulter les formations</Link>
          </div>
        )}
        {restoring && <div className="chat-status loading-status" role="status">Chargement de votre conversation…</div>}
        {sending && (
          <div className="chat-status chat-typing" role="status">
            L&apos;assistant prépare une réponse
            <span className="chat-typing-dots" aria-hidden="true"><span /><span /><span /></span>
          </div>
        )}
        <div ref={messageEnd} />
      </div>
      <div className="chat-input">
        <textarea
          ref={inputElement}
          rows={1}
          dir="auto"
          value={input}
          maxLength={MAX_MESSAGE_LENGTH}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              void send();
            }
          }}
          placeholder={quotaReached ? "Limite de messages atteinte" : "Écrivez en français, en anglais, en tunisien ou en arabizi…"}
          aria-label="Message"
          aria-describedby={length >= COUNTER_FROM ? "chat-length" : undefined}
          disabled={quotaReached}
        />
        {length >= COUNTER_FROM && (
          <span id="chat-length" className="chat-length" aria-live="polite">
            {length} / {MAX_MESSAGE_LENGTH}
          </span>
        )}
        <button className="btn" onClick={() => void send()} disabled={busy || quotaReached || !input.trim()}>
          Envoyer
        </button>
      </div>
    </div>
  );
}
