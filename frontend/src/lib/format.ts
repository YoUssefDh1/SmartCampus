// Nombres et numéros à la française : « 14,56 », « +216 58 625 031 ».
const GRADE = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });

export function formatGrade(value: number | string | null | undefined): string {
  if (value === null || value === undefined || value === "") return "";
  const number = typeof value === "number" ? value : Number(value);
  return Number.isFinite(number) ? GRADE.format(number) : String(value);
}

/** Groupe un numéro tunisien (8 chiffres) ; laisse les numéros étrangers tels quels. */
export function formatPhone(value: string): string {
  const digits = value.replace(/[^\d+]/g, "");
  const local = digits.startsWith("+216") ? digits.slice(4) : digits.startsWith("216") && digits.length === 11 ? digits.slice(3) : digits;
  if (/^\d{8}$/.test(local)) return `+216 ${local.slice(0, 2)} ${local.slice(2, 5)} ${local.slice(5)}`;
  return value;
}
