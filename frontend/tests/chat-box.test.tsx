import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ApiError } from "../src/lib/api/errors";
import { chatSessionStore } from "../src/lib/api/chatSession";
import { tokenStore } from "../src/lib/api/token";
import { sessionStore } from "../src/lib/auth/session";

const api = vi.hoisted(() => ({
  guest: vi.fn(),
  sessions: vi.fn(),
  history: vi.fn(),
  sendMessage: vi.fn(),
}));

vi.mock("@/lib/api/services", () => ({
  authApi: { guest: api.guest },
  chatApi: {
    sessions: api.sessions,
    history: api.history,
    sendMessage: api.sendMessage,
  },
}));

import ChatBox from "../src/components/ChatBox";

beforeEach(() => {
  localStorage.clear();
  tokenStore.clear();
  sessionStore.clear();
  chatSessionStore.clear();
  api.guest.mockReset();
  api.sessions.mockReset().mockResolvedValue({ items: [], total: 0 });
  api.history.mockReset().mockResolvedValue({ id: "conversation-1", messages: [] });
  api.sendMessage.mockReset();
});

afterEach(() => {
  cleanup();
  tokenStore.clear();
  sessionStore.clear();
  chatSessionStore.clear();
});

it("restores the saved conversation from the backend", async () => {
  tokenStore.set("guest-token");
  chatSessionStore.set("conversation-1");
  api.history.mockResolvedValue({
    id: "conversation-1",
    messages: [
      { id: "message-1", role: "user", content: "Je préparais mon bac." },
      { id: "message-2", role: "assistant", content: "Vous préparez le bac." },
      { id: "message-3", role: "system", content: "Do not display this." },
    ],
  });

  render(<ChatBox />);

  expect(await screen.findByText("Je préparais mon bac.")).toBeTruthy();
  expect(screen.getByText("Vous préparez le bac.")).toBeTruthy();
  expect(screen.queryByText("Do not display this.")).toBeNull();
  expect(screen.getByRole("log", { name: "Historique de la conversation" })).toBeTruthy();
  expect(api.history).toHaveBeenCalledWith("conversation-1");
});

it("finds the active backend conversation when no local conversation id is saved", async () => {
  tokenStore.set("guest-token");
  api.sessions.mockResolvedValue({
    items: [{ id: "active-conversation", status: "active" }],
    total: 1,
  });
  api.history.mockResolvedValue({
    id: "active-conversation",
    messages: [{ id: "message-1", role: "user", content: "Conversation récupérée." }],
  });

  render(<ChatBox />);

  expect(await screen.findByText("Conversation récupérée.")).toBeTruthy();
  expect(api.sessions).toHaveBeenCalledTimes(1);
  expect(api.history).toHaveBeenCalledWith("active-conversation");
});

const GUEST = {
  access_token: "guest-token",
  token_type: "bearer",
  role: "guest",
  session_id: "guest-1",
  expires_at: "2026-11-27T00:00:00Z",
};

async function sendText(text: string) {
  const input = screen.getByRole("textbox", { name: "Message" });
  await waitFor(() => expect(screen.queryByText("Chargement de votre conversation…")).toBeNull());
  fireEvent.change(input, { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));
}

it("uses the candidate account chat without creating a visitor session", async () => {
  sessionStore.set({
    accessToken: "candidate-token",
    refreshToken: "refresh-token",
    user: {
      id: "candidate-1",
      email: "candidate@example.test",
      full_name: "Candidate",
      role: "candidate",
      school_scope: null,
      is_active: true,
      created_at: "2026-12-07T00:00:00Z",
    },
  });
  api.sendMessage.mockResolvedValue({
    session_id: "candidate-conversation",
    reply: "Je peux vous aider à préparer votre préinscription.",
    language: "fr",
    sources: [],
    profile_updates: {},
    messages_remaining: null,
    next_action: "start_preregistration",
  });

  render(<ChatBox />);
  await sendText("Je veux préparer ma préinscription.");

  expect(await screen.findByText("Je peux vous aider à préparer votre préinscription.")).toBeTruthy();
  expect(api.guest).not.toHaveBeenCalled();
  expect(api.sendMessage).toHaveBeenCalledWith({
    session_id: undefined,
    message: "Je veux préparer ma préinscription.",
  });
});

it("renders answers as formatted text with their sources and the remaining guest messages", async () => {
  api.guest.mockResolvedValue(GUEST);
  api.sendMessage.mockResolvedValue({
    session_id: "conversation-1",
    reply: "Les frais sont :\n- **778 DT** par an [1]\n- [Site officiel](https://example.org/iit)",
    language: "fr",
    sources: [{ source_id: "s1", title: "Admission — Génie Informatique (IIT)", origin: "a.md", page: null }],
    profile_updates: {},
    messages_remaining: 2,
    next_action: "ask_question",
  });

  render(<ChatBox />);
  await sendText("Quels sont les frais ?");

  expect(await screen.findByText("778 DT")).toBeTruthy();
  expect(screen.getByText("778 DT").tagName).toBe("STRONG");
  const link = screen.getByRole("link", { name: "Site officiel" });
  expect(link.getAttribute("href")).toBe("https://example.org/iit");
  expect(link.getAttribute("rel")).toContain("noopener");
  expect(screen.queryByText(/\*\*/)).toBeNull();
  expect(screen.getByText("Admission — Génie Informatique (IIT)")).toBeTruthy();
  expect(screen.getByText("2 messages restants")).toBeTruthy();
});

it("ends the conversation with a clear card when the guest quota is used up", async () => {
  api.guest.mockResolvedValue(GUEST);
  api.sendMessage.mockRejectedValue(new ApiError(429, "GUEST_QUOTA_EXCEEDED", "Quota de messages invité dépassé"));

  render(<ChatBox />);
  await sendText("Encore une question");

  expect(await screen.findByText("Vous avez utilisé tous les messages gratuits de cette session.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Réessayer" })).toBeNull();
  expect(screen.getByRole("link", { name: "Consulter les formations" })).toBeTruthy();
  expect(screen.getByRole("textbox", { name: "Message" }).hasAttribute("disabled")).toBe(true);
});

it("asks the backend for a fresh conversation after « Nouvelle conversation »", async () => {
  api.guest.mockResolvedValue(GUEST);
  const reply = (session: string, text: string) => ({
    session_id: session, reply: text, language: "fr", sources: [], profile_updates: {}, next_action: "ask_question",
  });
  api.sendMessage
    .mockResolvedValueOnce(reply("old", "Première réponse."))
    .mockResolvedValueOnce(reply("new", "Réponse neuve."))
    .mockResolvedValueOnce(reply("new", "Suite."));

  render(<ChatBox />);
  await sendText("Première question");
  await screen.findByText("Première réponse.");

  fireEvent.click(screen.getByRole("button", { name: "Nouvelle conversation" }));
  expect(screen.queryByText("Première question")).toBeNull();
  await sendText("Autre sujet");
  await screen.findByText("Réponse neuve.");
  await sendText("Et ensuite ?");
  await screen.findByText("Suite.");

  expect(api.sendMessage.mock.calls[1][0]).toEqual({ session_id: undefined, message: "Autre sujet", new_conversation: true });
  expect(api.sendMessage.mock.calls[2][0]).toEqual({ session_id: "new", message: "Et ensuite ?" });
  expect(screen.queryByText("Première question")).toBeNull();
});

it("keeps the new empty conversation after a page reload instead of reopening the old one", async () => {
  tokenStore.set("guest-token");
  chatSessionStore.set("old");
  api.history.mockResolvedValue({ id: "old", messages: [{ id: "m1", role: "user", content: "Ancienne question" }] });
  api.sessions.mockResolvedValue({ items: [{ id: "old", status: "active" }], total: 1 });

  const first = render(<ChatBox />);
  await screen.findByText("Ancienne question");
  fireEvent.click(screen.getByRole("button", { name: "Nouvelle conversation" }));
  expect(localStorage.getItem("smartcampus_conversation_fresh")).toBe("1");

  // F5 : le composant repart de zéro et relit le stockage.
  first.unmount();
  api.history.mockClear();
  api.sessions.mockClear();
  render(<ChatBox />);
  await waitFor(() => expect(screen.queryByText("Chargement de votre conversation…")).toBeNull());
  expect(screen.queryByText("Ancienne question")).toBeNull();
  expect(api.sessions).not.toHaveBeenCalled();
  expect(api.history).not.toHaveBeenCalled();

  api.sendMessage.mockResolvedValue({
    session_id: "new", reply: "Réponse neuve.", language: "fr", sources: [], profile_updates: {},
    next_action: "ask_question",
  });
  await sendText("Autre sujet");
  await screen.findByText("Réponse neuve.");
  expect(api.sendMessage.mock.calls[0][0]).toEqual({ session_id: undefined, message: "Autre sujet", new_conversation: true });
  expect(localStorage.getItem("smartcampus_conversation_fresh")).toBeNull();
  expect(localStorage.getItem("smartcampus_conversation_id")).toBe("new");
});

it("offers starter questions in several languages before the first message", async () => {
  render(<ChatBox />);
  expect(await screen.findByRole("button", { name: /^Chnowa chourout el admission fel ISB\s\?$/ })).toBeTruthy();
  expect(screen.getByRole("button", { name: "What languages do I need for the ISB MBA?" })).toBeTruthy();
});

it("offers retry after a transient send failure without duplicating the user bubble", async () => {
  api.guest.mockResolvedValue({
    access_token: "guest-token",
    token_type: "bearer",
    role: "guest",
    session_id: "guest-1",
    expires_at: "2026-11-27T00:00:00Z",
  });
  api.sendMessage
    .mockRejectedValueOnce(new ApiError(0, "NETWORK_ERROR", "Server unavailable"))
    .mockResolvedValueOnce({
      session_id: "conversation-1",
      reply: "Je peux vous aider.",
      language: "fr",
      sources: [],
      profile_updates: {},
      next_action: "ask_question",
    });

  render(<ChatBox />);
  const input = screen.getByRole("textbox", { name: "Message" });
  const sendButton = screen.getByRole("button", { name: "Envoyer" });
  await waitFor(() => expect(input.hasAttribute("disabled")).toBe(false));
  fireEvent.change(input, { target: { value: "J'ai besoin d'aide." } });
  fireEvent.click(sendButton);

  fireEvent.click(await screen.findByRole("button", { name: "Réessayer" }));
  expect(await screen.findByText("Je peux vous aider.")).toBeTruthy();
  expect(screen.getAllByText("J'ai besoin d'aide.")).toHaveLength(1);
  expect(api.guest).toHaveBeenCalledTimes(1);
  expect(api.sendMessage).toHaveBeenCalledTimes(2);
});
