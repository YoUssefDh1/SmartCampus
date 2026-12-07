// Un dépôt, un rapport, une préinscription ou un entretien vient de changer : le suivi du dossier
// (étapes en haut de l'espace candidat) se met à jour sans recharger la page.
const EVENT = "smartcampus:dossier-changed";

export function notifyDossierChanged() {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(EVENT));
}

export function onDossierChanged(listener: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  window.addEventListener(EVENT, listener);
  return () => window.removeEventListener(EVENT, listener);
}

/** Ouvre une étape de l'espace candidat (#documents, #pre-analyse, #preinscription, #entretien). */
export function openDossierStep(step: string) {
  if (typeof window === "undefined") return;
  if (window.location.hash !== `#${step}`) window.location.hash = step;
  window.scrollTo({ top: 0, behavior: "smooth" });
}
