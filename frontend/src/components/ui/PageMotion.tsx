"use client";

import { useLayoutEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { cancelAccessTransition } from "@/components/auth/authNavigation";

export default function PageMotion() {
  const pathname = usePathname();
  const previousPath = useRef(pathname);

  useLayoutEffect(() => {
    const content = document.getElementById("contenu");
    const authPage = pathname === "/login" || pathname === "/register";
    content?.toggleAttribute("data-auth-page", authPage);
    if (previousPath.current === pathname) return;
    previousPath.current = pathname;
    cancelAccessTransition(pathname);
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (authPage || !content?.animate || motion.matches || content.querySelector(".not-found")) return;
    if (content.getAnimations().some((item) =>
      "animationName" in item && item.animationName === "route-appear")) return;

    const style = getComputedStyle(content);
    const animation = content.animate(
      [{ opacity: Number(style.getPropertyValue("--motion-route-start")) }, { opacity: 1 }],
      {
        duration: Number(style.getPropertyValue("--motion-route-ms")),
        easing: style.getPropertyValue("--motion-ease").trim(),
      },
    );
    const cancel = () => animation.cancel();
    motion.addEventListener("change", cancel, { once: true });
    content.addEventListener("focusin", cancel, { once: true });
    return () => {
      motion.removeEventListener("change", cancel);
      content.removeEventListener("focusin", cancel);
      cancel();
    };
  }, [pathname]);

  return null;
}
