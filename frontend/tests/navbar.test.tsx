import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import Navbar from "../src/components/Navbar";
import { sessionStore } from "../src/lib/auth/session";

const router = vi.hoisted(() => ({ push: vi.fn() }));

vi.mock("next/navigation", () => ({
  usePathname: () => "/programs/engineering",
  useRouter: () => router,
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    onClick,
    ...props
  }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
    <a
      href={href}
      onClick={(event) => {
        event.preventDefault();
        onClick?.(event);
      }}
      {...props}
    >
      {children}
    </a>
  ),
}));

afterEach(() => {
  cleanup();
  sessionStore.clear();
});

it("exposes a controllable mobile navigation menu", () => {
  render(<Navbar />);

  const toggle = screen.getByRole("button", { name: "Ouvrir le menu" });
  expect(toggle.getAttribute("aria-expanded")).toBe("false");
  expect(screen.getByRole("link", { name: "Formations" }).getAttribute("aria-current")).toBe("page");
  fireEvent.click(toggle);
  expect(toggle.getAttribute("aria-expanded")).toBe("true");
  expect(screen.getByRole("navigation", { name: "Navigation principale" })).toBeTruthy();

  fireEvent.click(screen.getByRole("link", { name: "Formations" }));
  expect(toggle.getAttribute("aria-expanded")).toBe("false");
});

it("offers to sign in, then shows the account and signs out", async () => {
  const { rerender } = render(<Navbar />);
  expect(screen.getByRole("link", { name: "Se connecter" }).getAttribute("href"))
    .toBe("/login?next=%2Fprograms%2Fengineering");

  vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 204 })));
  act(() => sessionStore.set({
    accessToken: "access", refreshToken: "refresh",
    user: { id: "u1", email: "amira@example.test", full_name: "Amira Ben Salah", role: "candidate",
      school_scope: null, is_active: true, created_at: "2026-12-06T00:00:00Z" },
  }));
  rerender(<Navbar />);
  expect(screen.getByText("Amira")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Se déconnecter" }));
  expect(sessionStore.get()).toBeNull();
  expect(router.push).toHaveBeenCalledWith("/");
  expect(screen.getByRole("link", { name: "Se connecter" })).toBeTruthy();
  vi.unstubAllGlobals();
});
