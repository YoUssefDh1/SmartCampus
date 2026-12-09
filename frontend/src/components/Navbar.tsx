"use client";
import { useState } from "react";
import Link from "next/link";
import AccessLink from "@/components/auth/AccessLink";
import { usePathname, useRouter } from "next/navigation";
import { signOut } from "@/lib/auth/actions";
import { roleLabel, roleShortLabel, toolsFor } from "@/lib/auth/roles";
import { homeFor } from "@/lib/auth/session";
import { useSession } from "@/lib/auth/useSession";
import { SCHOOLS } from "@/lib/schools";
import { SchoolEmblem } from "@/components/SchoolMark";
import ThemeToggle from "@/components/ui/ThemeToggle";
import NavActiveIndicator from "@/components/ui/NavActiveIndicator";

interface NavItem { href: string; label: string }

const HOME: NavItem = { href: "/", label: "Accueil" };

/** Les liens dépendent de qui regarde : un visiteur ne voit pas l'espace du personnel,
 * un responsable ne voit que ses outils. L'accueil reste accessible à tous, connectés compris. */
function linksFor(role: string | null): NavItem[] {
  if (!role) return [HOME, { href: "/programs", label: "Formations" }];
  if (role === "candidate") return [HOME, { href: "/programs", label: "Formations" }, { href: "/candidate", label: "Mon dossier" }];
  const tools = toolsFor(role).map((tool) => ({ href: tool.href, label: tool.label }));
  // Un seul outil : l'accueil de l'espace y renvoie directement, inutile de l'afficher.
  return [HOME, ...(tools.length === 1 ? tools : [{ href: "/manager", label: "Espace responsable" }, ...tools])];
}

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const pathname = usePathname();
  const router = useRouter();
  const session = useSession();
  const role = session?.user.role ?? null;
  const isStaff = !!role && homeFor(role) === "/manager";
  const firstName = session?.user.full_name.trim().split(/\s+/)[0] ?? "";
  const authPage = pathname === "/login" || pathname === "/register";
  const links = linksFor(role);
  const close = () => setMenuOpen(false);

  function logOut() {
    close();
    signOut();
    router.push("/");
  }

  function isCurrent(href: string) {
    if (pathname === href) return true;
    // « Espace responsable » ne s'allume pas quand un de ses outils a son propre lien.
    if (href === "/" || !pathname.startsWith(`${href}/`)) return false;
    return !links.some((other) => other.href !== href && other.href.startsWith(`${href}/`) && pathname.startsWith(other.href));
  }

  return (
    <header className="nav">
      <Link href="/" className="brand" aria-label={`SmartCampus, ${SCHOOLS.map((s) => s.code).join(", ")} : retour à l'accueil`}>
        <span className="brand-wordmark">Smart<span>Campus</span></span>
        <span className="brand-schools" aria-hidden="true">
          {SCHOOLS.map((school) => (
            <SchoolEmblem key={school.code} code={school.code} height={26} />
          ))}
        </span>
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
        <NavActiveIndicator />
        {links.map((link) => {
          const current = isCurrent(link.href);
          return (
            <Link
              key={link.href}
              href={link.href}
              className={`nav-link${current ? " nav-link-active" : ""}`}
              aria-current={current ? "page" : undefined}
              onClick={close}
            >
              {link.href === "/" && (
                <svg className="nav-home-icon" aria-hidden="true" viewBox="0 0 20 20" fill="none">
                  <path d="M3.5 9 10 3.5 16.5 9M5.5 7.5v8.5h3.25v-4.5h2.5V16h3.25V7.5" />
                </svg>
              )}
              {link.label}
            </Link>
          );
        })}
        {!isStaff && (
          <Link
            href="/chat"
            className={`nav-link nav-link-chat${pathname === "/chat" ? " nav-link-active" : ""}`}
            aria-current={pathname === "/chat" ? "page" : undefined}
            onClick={close}
          >
            <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
              <path d="M17 9.5a6.5 6.5 0 0 1-6.5 6.5H6l-3 1.7v-4.2A6.5 6.5 0 1 1 17 9.5Z" />
              <path d="M6.5 9.5h7M6.5 7h4" />
            </svg>
            Assistant
          </Link>
        )}
        <div className="nav-account">
          {session ? (
            <>
              <span className="nav-user" title={session.user.email}>
                <span className="nav-user-name">{firstName}</span>
                {isStaff && (
                  <span className="nav-user-role" title={roleLabel(session.user.role)}>
                    {roleShortLabel(session.user.role)}
                  </span>
                )}
              </span>
              <button className="nav-logout" type="button" onClick={logOut}>Se déconnecter</button>
            </>
          ) : (
            <>
              <AccessLink
                href={pathname === "/login" ? pathname
                  : `/login${pathname === "/" || authPage ? "" : `?next=${encodeURIComponent(pathname)}`}`}
                scroll={!authPage}
                className={`nav-link${pathname === "/login" ? " nav-link-active" : ""}`}
                aria-current={pathname === "/login" ? "page" : undefined}
                onClick={close}
              >
                Se connecter
              </AccessLink>
              <AccessLink
                href="/register"
                scroll={!authPage}
                className={`nav-link nav-link-cta${pathname === "/register" ? " nav-link-active" : ""}`}
                aria-current={pathname === "/register" ? "page" : undefined}
                onClick={close}
              >
                Créer un compte
              </AccessLink>
            </>
          )}
        </div>
      </nav>
      <ThemeToggle />
    </header>
  );
}
