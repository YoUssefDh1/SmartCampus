"use client";

import { useEffect, useRef, useState } from "react";
import { colorPreference, themeStorageKey } from "./theme";

const prefers = (query: string) => typeof window.matchMedia === "function" && window.matchMedia(query).matches;
const isDark = () => (document.documentElement.dataset.theme ??
  (prefers(colorPreference) ? "dark" : "light")) === "dark";

export default function ThemeToggle() {
  const [dark, setDark] = useState(false);
  const transitioning = useRef(false);

  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(colorPreference);
    const sync = () => {
      const root = document.documentElement;
      if (root.dataset.themePreference !== "manual") root.dataset.theme = media.matches ? "dark" : "light";
      setDark(isDark());
    };
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);

  function toggle(event: React.MouseEvent<HTMLButtonElement>) {
    if (transitioning.current) return;
    const root = document.documentElement;
    const next = isDark() ? "light" : "dark";
    const apply = () => {
      root.dataset.theme = next;
      root.dataset.themePreference = "manual";
      setDark(next === "dark");
      try { localStorage.setItem(themeStorageKey, next); } catch {}
    };
    if (!document.startViewTransition || prefers("(prefers-reduced-motion: reduce)")) {
      apply();
      return;
    }

    const box = event.currentTarget.getBoundingClientRect();
    const x = box.left + box.width / 2;
    const y = box.top + box.height / 2;
    const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    const from = `circle(0px at ${x}px ${y}px)`;
    const to = `circle(${radius}px at ${x}px ${y}px)`;
    const reverse = next === "light";
    transitioning.current = true;
    root.dataset.themeTransition = reverse ? "reverse" : "forward";
    const transition = document.startViewTransition(apply);
    void transition.ready.then(() => {
      root.animate({ clipPath: reverse ? [to, from] : [from, to] }, {
        duration: 420,
        easing: "cubic-bezier(.4, 0, .2, 1)",
        pseudoElement: reverse ? "::view-transition-old(root)" : "::view-transition-new(root)",
      });
    }).catch(() => {});
    void transition.finished.catch(() => {}).finally(() => {
      delete root.dataset.themeTransition;
      transitioning.current = false;
    });
  }

  return (
    <button className="theme-toggle" type="button" aria-label="Mode sombre" aria-pressed={dark} onClick={toggle}>
      <svg className="theme-moon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
        <path d="M20.8 14.2A9 9 0 0 1 9.8 3.2 9 9 0 1 0 20.8 14.2Z" />
      </svg>
      <svg className="theme-sun" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
        <circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" />
      </svg>
    </button>
  );
}
