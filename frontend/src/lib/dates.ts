// Dates lisibles d'un coup d'œil : « mar. 8 déc. · 10:00–11:00 ».
const DAY = new Intl.DateTimeFormat("fr-FR", { weekday: "short", day: "numeric", month: "short" });
const TIME = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" });

export function formatSlot(startsAt: string, endsAt?: string | null): string {
  const start = new Date(startsAt);
  const time = endsAt ? `${TIME.format(start)}–${TIME.format(new Date(endsAt))}` : TIME.format(start);
  return `${DAY.format(start)} · ${time}`;
}

export function formatDay(value: string): string {
  return new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", year: "numeric" }).format(new Date(value));
}
