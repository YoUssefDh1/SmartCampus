// Choix de l'établissement : même contrôle dans le catalogue public et dans l'espace responsable.
// La liste vient de la base (table institution) : un nouvel établissement apparaît sans changer ce code.
import type { Institution } from "@/types/api";

// Au-delà, des boutons côte à côte deviennent illisibles : liste déroulante.
const MAX_BUTTONS = 4;

export default function SchoolFilter({ value, onChange, schools }: {
  value: string; onChange: (value: string) => void; schools: Pick<Institution, "code" | "name">[];
}) {
  if (schools.length < 2) return null;

  if (schools.length > MAX_BUTTONS) {
    return (
      <select value={value} onChange={(e) => onChange(e.target.value)} aria-label="Établissement">
        <option value="">Tous les établissements</option>
        {schools.map((s) => <option key={s.code} value={s.code}>{s.code} · {s.name}</option>)}
      </select>
    );
  }

  const options = [{ code: "", name: "Tous les établissements" }, ...schools];
  return (
    <div className="segmented" role="group" aria-label="Établissement">
      {options.map((option) => (
        <button
          key={option.code || "all"}
          type="button"
          className="segmented-option"
          title={option.code ? option.name : undefined}
          aria-pressed={value === option.code}
          onClick={() => onChange(option.code)}
        >
          {option.code ? option.code : "Tous"}
        </button>
      ))}
    </div>
  );
}
