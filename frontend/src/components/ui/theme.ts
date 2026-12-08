export const themeStorageKey = "smartcampus-color-theme";
export const colorPreference = "(prefers-color-scheme: dark)";

export const themeBootstrap = `(() => {
  const root = document.documentElement;
  let saved;
  try { saved = localStorage.getItem("${themeStorageKey}"); } catch {}
  if (saved === "light" || saved === "dark") {
    root.dataset.theme = saved;
    root.dataset.themePreference = "manual";
  } else {
    root.dataset.theme = matchMedia("${colorPreference}").matches ? "dark" : "light";
  }
})();`;
