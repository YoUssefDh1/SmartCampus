import { schoolBrand } from "@/lib/schools";

/**
 * Repère d'établissement : le logo de l'école et son sigle. Une école sans identité connue garde
 * une simple étiquette, pour que la carte reste lisible.
 */
export default function SchoolMark({ code, size = "sm" }: { code: string; size?: "sm" | "md" }) {
  const school = schoolBrand(code);
  if (!school) return <span className="tag">{code}</span>;
  const height = size === "md" ? 40 : 26;
  return (
    <span className={`school-mark school-mark-${size}`} title={school.name}>
      <SchoolLogo code={school.code} height={height} decorative />
      <span>{school.code}</span>
    </span>
  );
}

/** Logo complet de l'école, sur une surface claire. */
export function SchoolLogo({ code, height = 56, loading, decorative = false }: {
  code: string;
  height?: number;
  loading?: "eager" | "lazy";
  decorative?: boolean;
}) {
  const school = schoolBrand(code);
  if (!school) return null;
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img className="school-logo" src={school.logo} alt={decorative ? "" : school.name} loading={loading} decoding="async" height={height} width={Math.round(height * school.logoRatio)} />
  );
}
