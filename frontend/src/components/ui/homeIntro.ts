export const homeIntroBootstrap = `(() => {
  const navigation = performance.getEntriesByType("navigation")[0];
  const motion = matchMedia("(prefers-reduced-motion: no-preference)");
  if (location.pathname !== "/" || location.hash || navigation?.type === "back_forward" || !motion.matches ||
      !CSS.supports("clip-path: inset(0)") || !CSS.supports("selector(body:has(.home-hero))")) return;

  const root = document.documentElement;
  const listeners = new AbortController();
  const stop = () => {
    delete root.dataset.homeIntro;
    listeners.abort();
  };
  const options = { signal: listeners.signal };
  root.dataset.homeIntro = "";
  document.addEventListener("animationend", (event) => {
    if (event.animationName === "enter" && event.target.matches(".home-examples")) stop();
  }, options);
  document.addEventListener("focusin", stop, options);
  document.addEventListener("pointerdown", stop, options);
  motion.addEventListener("change", stop, options);
  window.addEventListener("pagehide", stop, options);
})();`;
