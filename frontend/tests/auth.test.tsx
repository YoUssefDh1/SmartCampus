import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import AuthForm from "../src/components/auth/AuthForm";
import RequireAccount from "../src/components/auth/RequireAccount";
import { request } from "../src/lib/api/client";
import { chatApi } from "../src/lib/api/services";
import { tokenStore } from "../src/lib/api/token";
import { safeNext, sessionStore } from "../src/lib/auth/session";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/candidate" }));
vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) =>
    <a href={href} {...props}>{children}</a>,
}));

const USER = {
  id: "user-1", email: "amira@example.test", full_name: "Amira Ben Salah", role: "candidate",
  school_scope: null, is_active: true, created_at: "2026-12-06T00:00:00Z",
};

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

beforeEach(() => {
  localStorage.clear();
  sessionStore.clear();
  tokenStore.clear();
  router.replace.mockReset();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("signs in and returns to the requested page", async () => {
  const fetchMock = vi.fn(async () => json(200, {
    access_token: "access-1", refresh_token: "refresh-1", token_type: "bearer", expires_in: 1800, user: USER,
  }));
  vi.stubGlobal("fetch", fetchMock);

  render(<AuthForm mode="login" next="/candidate" />);
  fill("Adresse e-mail", " amira@example.test ");
  fill("Mot de passe", "SecurePassword123!");
  fireEvent.click(screen.getByRole("button", { name: "Se connecter" }));

  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/candidate"));
  expect(sessionStore.get()).toMatchObject({ accessToken: "access-1", refreshToken: "refresh-1" });
  const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
  expect(JSON.parse(String(init.body))).toEqual({ email: "amira@example.test", password: "SecurePassword123!" });
  expect((init.headers as Record<string, string>).Authorization).toBeUndefined();
});

it("explains a wrong password without opening a session", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => json(401, {
    error: { code: "INVALID_CREDENTIALS", message: "Identifiants d'authentification invalides.", details: [], request_id: null },
  })));

  render(<AuthForm mode="login" />);
  fill("Adresse e-mail", "amira@example.test");
  fill("Mot de passe", "wrong-password");
  fireEvent.click(screen.getByRole("button", { name: "Se connecter" }));

  expect(await screen.findByText("Adresse e-mail ou mot de passe incorrect.")).toBeTruthy();
  expect(sessionStore.get()).toBeNull();
  expect((screen.getByLabelText("Mot de passe") as HTMLInputElement).value).toBe("");
});

it("creates a candidate account, then opens its session", async () => {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => String(input).endsWith("/auth/register")
    ? json(201, USER)
    : json(200, { access_token: "access-1", refresh_token: "refresh-1", token_type: "bearer", expires_in: 1800, user: USER }));
  vi.stubGlobal("fetch", fetchMock);

  render(<AuthForm mode="register" />);
  fill("Prénom et nom", "Amira Ben Salah");
  fill("Adresse e-mail", "amira@example.test");
  fill("Mot de passe", "SecurePassword123!");
  fireEvent.click(screen.getByRole("button", { name: "Créer mon compte" }));

  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/candidate"));
  expect(fetchMock.mock.calls.map(([url]) => String(url).split("/api/v1")[1])).toEqual(["/auth/register", "/auth/login"]);
});

it("sends a visitor to the login page, then shows the candidate space once signed in", async () => {
  render(<RequireAccount roles={["candidate"]}><p>Mes documents</p></RequireAccount>);
  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login?next=%2Fcandidate"));
  expect(screen.queryByText("Mes documents")).toBeNull();

  act(() => sessionStore.set({ accessToken: "a", refreshToken: "r", user: USER }));
  expect(await screen.findByText("Mes documents")).toBeTruthy();
});

it("keeps staff accounts out of the candidate space", async () => {
  sessionStore.set({ accessToken: "a", refreshToken: "r", user: { ...USER, role: "iit_manager" } });
  render(<RequireAccount roles={["candidate"]}><p>Mes documents</p></RequireAccount>);
  expect(await screen.findByRole("heading", { name: "Espace réservé" })).toBeTruthy();
  expect(screen.queryByText("Mes documents")).toBeNull();
});

it("renews an expired access token once and replays the request", async () => {
  sessionStore.set({ accessToken: "expired", refreshToken: "refresh-1", user: USER });
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input).split("/api/v1")[1];
    if (path === "/auth/refresh") return json(200, { access_token: "fresh", refresh_token: "refresh-2" });
    const auth = (init?.headers as Record<string, string>).Authorization;
    return auth === "Bearer fresh" ? json(200, { ok: true })
      : json(401, { error: { code: "UNAUTHORIZED", message: "Jeton expiré", details: [], request_id: null } });
  });
  vi.stubGlobal("fetch", fetchMock);

  await expect(request("/candidates/me/documents")).resolves.toEqual({ ok: true });
  expect(sessionStore.get()).toMatchObject({ accessToken: "fresh", refreshToken: "refresh-2" });
  expect(fetchMock).toHaveBeenCalledTimes(3);
});

it("closes the session when the refresh token is no longer valid", async () => {
  sessionStore.set({ accessToken: "expired", refreshToken: "revoked", user: USER });
  vi.stubGlobal("fetch", vi.fn(async () =>
    json(401, { error: { code: "INVALID_REFRESH_TOKEN", message: "x", details: [], request_id: null } })));

  await expect(request("/candidates/me/documents")).rejects.toMatchObject({ status: 401 });
  expect(sessionStore.get()).toBeNull();
});

it("keeps using the visitor session for the chat after signing in", async () => {
  tokenStore.set("guest-token");
  sessionStore.set({ accessToken: "candidate-token", refreshToken: "r", user: USER });
  const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => String(input).includes("/chat/")
    ? json(200, { items: [], total: 0 })
    : json(200, { items: [], total: 0, page: 1, size: 100 }));
  vi.stubGlobal("fetch", fetchMock);

  await chatApi.sessions();
  await request("/candidates/me/documents");
  const headers = fetchMock.mock.calls.map(([, init]) => (init?.headers as Record<string, string>).Authorization);
  expect(headers).toEqual(["Bearer guest-token", "Bearer candidate-token"]);
});

it("only follows internal return paths", () => {
  expect(safeNext("/candidate")).toBe("/candidate");
  expect(safeNext("//evil.example")).toBeNull();
  expect(safeNext("https://evil.example")).toBeNull();
  expect(safeNext("/\\evil.example")).toBeNull();
});
