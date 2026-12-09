import type { CSSProperties } from "react";
import { schoolBrand, type SchoolBrand } from "@/lib/schools";

/**
 * Repère d'établissement : l'emblème de l'école et son sigle. À petite taille, le logo complet devient
 * illisible ; l'emblème reste net. Une école sans emblème garde son seul sigle, une école inconnue
 * une simple étiquette.
 */
export default function SchoolMark({ code, size = "sm" }: { code: string; size?: "sm" | "md" }) {
  const school = schoolBrand(code);
  if (!school) return <span className="tag">{code}</span>;
  const height = size === "md" ? 40 : 26;
  return (
    <span className={`school-mark school-mark-${size}`} title={school.name}>
      <SchoolEmblem code={school.code} height={height} />
      <span>{school.code}</span>
    </span>
  );
}

/** Emblème seul, décoratif : le sigle ou le nom de l'école l'accompagne toujours. */
export function SchoolEmblem({ code, height = 24 }: { code: string; height?: number }) {
  const school = schoolBrand(code);
  if (!school?.emblem) return null;
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img className="school-emblem" src={school.emblem} alt="" decoding="async" height={height}
      width={Math.round(height * (school.emblemRatio ?? 1))} />
  );
}

/**
 * Logo complet de l'école. Sur une surface sombre, il est posé sur une plaque claire (CSS).
 * Tant que l'école n'a pas fourni de logo, son sigle en tient lieu, sur la même plaque.
 */
export function SchoolLogo({ code, height = 56, loading, decorative = false }: {
  code: string;
  height?: number;
  loading?: "eager" | "lazy";
  decorative?: boolean;
}) {
  const school = schoolBrand(code);
  if (!school) return null;
  if (!school.logo) {
    return (
      <span className="school-logo school-logo-text" style={{ "--logo-height": `${height}px` } as CSSProperties}
        role={decorative ? undefined : "img"} aria-label={decorative ? undefined : school.name}
        aria-hidden={decorative || undefined}>
        {school.code}
      </span>
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img className="school-logo" src={school.logo} alt={decorative ? "" : school.name} loading={loading} decoding="async"
      height={height} width={Math.round(height * (school.logoRatio ?? 1))} />
  );
}

/** Coordonnées publiées par l'école ; celles qu'elle n'a pas communiquées sont absentes. */
export function SchoolContact({ school }: { school: SchoolBrand }) {
  return (
    <>
      {school.email && <a href={`mailto:${school.email}`}>{school.email}</a>}
      {school.phone && <a href={`tel:${school.tel ?? school.phone}`}>{school.phone}</a>}
      {school.website && <a href={school.website} rel="noopener noreferrer" target="_blank">
        {school.website.replace(/^https?:\/\//, "")}</a>}
      {school.address && <span>{school.address}</span>}
    </>
  );
}
