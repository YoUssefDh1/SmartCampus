"use client";

import { useLayoutEffect, useRef } from "react";

export default function NavActiveIndicator() {
  const indicator = useRef<HTMLSpanElement>(null);

  useLayoutEffect(() => {
    const node = indicator.current;
    const nav = node?.closest("nav");
    if (!node || !nav) return;

    function align() {
      if (!node || !nav) return;
      const active = nav.querySelector<HTMLAnchorElement>('a[aria-current="page"]');
      const bounds = active?.getBoundingClientRect();
      if (!bounds?.width) {
        delete node.dataset.positioned;
        return;
      }
      const parent = nav.getBoundingClientRect();
      const inset = Math.min(10, bounds.width / 5);
      node.style.setProperty("--nav-indicator-x", `${bounds.left - parent.left + inset}px`);
      node.style.setProperty("--nav-indicator-y", `${bounds.bottom - parent.top - 5}px`);
      node.style.setProperty("--nav-indicator-scale", String(bounds.width - 2 * inset));
      node.dataset.positioned = "";
    }

    // Sans ces observateurs (anciens navigateurs, tests), le soulignement CSS par lien reste en place.
    if (typeof MutationObserver === "undefined" || typeof ResizeObserver === "undefined") return;
    const changes = new MutationObserver(align);
    const resize = new ResizeObserver(align);
    changes.observe(nav, { childList: true, subtree: true, attributes: true, attributeFilter: ["aria-current"] });
    resize.observe(nav);
    align();
    return () => { changes.disconnect(); resize.disconnect(); };
  }, []);

  return <span className="campus-nav-indicator" ref={indicator} aria-hidden="true" />;
}
