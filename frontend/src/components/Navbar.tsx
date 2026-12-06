"use client";
import { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { signOut } from "@/lib/auth/actions";
import { useSession } from "@/lib/auth/useSession";

const links = [
  { href: "/", label: "Accueil" },
  { href: "/programs", label: "Formations" },
  { href: "/candidate", label: "Espace candidat" },
  { href: "/manager", label: "Espace responsable" },
];

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const pathname = usePathname();
  const router = useRouter();
  const session = useSession();
  const firstName = session?.user.full_name.trim().split(/\s+/)[0] ?? "";
  const authPage = pathname === "/login" || pathname === "/register";

  function logOut() {
    setMenuOpen(false);
    signOut();
    router.push("/");
  }

  return (
    <header className="nav">
      <Link href="/" className="brand" aria-label="SmartCampus, accueil">
        <span className="brand-wordmark">Smart<span>Campus</span></span>
      </Link>
      <button
        className="nav-toggle"
        type="button"
        aria-expanded={menuOpen}
        aria-controls="main-navigation"
        aria-label={menuOpen ? "Fermer le menu" : "Ouvrir le menu"}
        onClick={() => setMenuOpen((open) => !open)}
      >
        <span className={`menu-icon${menuOpen ? " menu-icon-open" : ""}`} aria-hidden="true">
          <span />
          <span />
        </span>
        <span>{menuOpen ? "Fermer" : "Menu"}</span>
      </button>
      <nav id="main-navigation" aria-label="Navigation principale" className={menuOpen ? "nav-open" : ""}>
        {links.map((link) => {
          const current = pathname === link.href || (link.href !== "/" && pathname.startsWith(`${link.href}/`));
          return (
            <Link
              key={link.href}
              href={link.href}
              className={`nav-link${current ? " nav-link-active" : ""}`}
              aria-current={current ? "page" : undefined}
              onClick={() => setMenuOpen(false)}
            >
              {link.label}
            </Link>
          );
        })}
        <div className="nav-account">
          {session ? (
            <>
              <span className="nav-user" title={session.user.email}>{firstName}</span>
              <button className="nav-logout" type="button" onClick={logOut}>Se déconnecter</button>
            </>
          ) : (
            <Link
              href={authPage ? pathname : `/login${pathname === "/" ? "" : `?next=${encodeURIComponent(pathname)}`}`}
              className={`nav-link${authPage ? " nav-link-active" : ""}`}
              aria-current={authPage ? "page" : undefined}
              onClick={() => setMenuOpen(false)}
            >
              Se connecter
            </Link>
          )}
        </div>
        <Link
          href="/chat"
          className={`nav-link nav-link-assistant${pathname === "/chat" ? " nav-link-active" : ""}`}
          aria-current={pathname === "/chat" ? "page" : undefined}
          onClick={() => setMenuOpen(false)}
        >
          <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
            <path d="M17 9.5a6.5 6.5 0 0 1-6.5 6.5H6l-3 1.7v-4.2A6.5 6.5 0 1 1 17 9.5Z" />
            <path d="M6.5 9.5h7M6.5 7h4" />
          </svg>
          Assistant
        </Link>
      </nav>
    </header>
  );
}
