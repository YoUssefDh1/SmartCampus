interface AccessTransition {
  destination: string;
  release?: (skip?: boolean) => void;
  cancelled: boolean;
}

let pending: AccessTransition | undefined;

export function isAccessSwitch(from: string, to: string) {
  return (from === "/login" && to === "/register") || (from === "/register" && to === "/login");
}

export function startAccessTransition(from: string, to: string, navigate: () => void) {
  const root = document.documentElement;
  if (!isAccessSwitch(from, to) || !document.startViewTransition ||
      root.hasAttribute("data-theme-transition") ||
      matchMedia("(prefers-reduced-motion: reduce)").matches) return false;
  if (pending) return true;

  const turn: AccessTransition = { destination: to, cancelled: false };
  pending = turn;
  root.dataset.accessTransition = to === "/register" ? "forward" : "back";

  let transition: ViewTransition;
  try {
    transition = document.startViewTransition(() => new Promise<void>((resolve, reject) => {
      if (turn.cancelled) {
        transition.skipTransition();
        resolve();
        return;
      }
      // An authentication route can stream through the common loading boundary.
      const deadline = window.setTimeout(() => turn.release?.(true), 450);
      turn.release = (skip = false) => {
        window.clearTimeout(deadline);
        if (skip) transition.skipTransition();
        resolve();
      };
      try {
        navigate();
      } catch (error) {
        window.clearTimeout(deadline);
        reject(error);
      }
    }));
  } catch {
    pending = undefined;
    delete root.dataset.accessTransition;
    return false;
  }

  void transition.ready.catch(() => {});
  void transition.updateCallbackDone.catch(() => {});
  void transition.finished.catch(() => {}).finally(() => {
    pending = undefined;
    // The transition already brought the new form in: without this mark, removing the
    // attribute would start the CSS entrance animation again on the live form (a twitch).
    document.querySelector<HTMLElement>(".auth-access .auth-content")?.setAttribute("data-access-entered", "");
    delete root.dataset.accessTransition;
  });
  return true;
}

export function commitAccessForm(destination: string) {
  if (pending?.destination === destination) pending.release?.();
}

export function cancelAccessTransition(pathname: string) {
  if (!pending || pending.destination === pathname) return;
  pending.cancelled = true;
  pending.release?.(true);
}
