"""Génère les migrations du catalogue officiel à partir de la base de connaissances RAG.

    python -m scripts.build_official_catalog            # écrit migrations/007_official_catalog.sql (IIT, ISB)
    python -m scripts.build_official_catalog 012        # écrit migrations/012_catalog_2i2s.sql (2I2S)
    python -m scripts.build_official_catalog 013        # écrit migrations/013_catalog_isa.sql (ISA)

Les fiches de data/knowledge_base (brochure, admission, programme) sont la source : présentation,
débouchés et plans d'études en sont extraits ; les métadonnées qui demandent un choix (code,
cycle, spécialités, conditions structurées, frais) sont décrites ci-dessous, une formation par
entrée. Une information absente des fiches reste absente : rien n'est inventé (pas de frais ISB,
pas de capacité d'accueil, pas de modalités de paiement).

La migration ne s'exécute qu'une fois (app.db.migrate) : les modifications faites ensuite par les
responsables dans le back-office ne sont jamais écrasées. Pour une nouvelle année, générer une
nouvelle migration plutôt que de modifier celle-ci.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KB = ROOT / "data" / "knowledge_base"
OUT = ROOT / "migrations" / "007_official_catalog.sql"

YEAR = "2026-2027"
VALID_FROM = "2026-09-01"
VALID_UNTIL = "2027-08-31"

BAC_SCIENTIFIC = ["Mathématiques", "Sciences expérimentales", "Informatique", "Technique"]
BAC_IIT_LICENCE = ["Mathématiques", "Sciences expérimentales", "Informatique", "Économie et gestion", "Technique"]
BAC_ALL = ["Mathématiques", "Sciences expérimentales", "Technique", "Informatique", "Économie et gestion",
           "Lettres", "Sport"]

IIT_FEES_NOTE = ("1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % "
                 "à partir de la 2e année. Pour un montant à jour, contacter l'IIT.")


@dataclass
class Req:
    kind: str
    description: str
    category: str = "admission"
    bac: list[str] | None = None
    required: str | None = None          # code d'une formation exigée (ex. le cycle préparatoire)
    mandatory: bool = True


@dataclass
class Spec:
    name: str
    sources: list[str] = field(default_factory=list)   # fiches propres à la spécialité (licence IIT)
    labels: list[str] = field(default_factory=list)    # étiquettes du plan d'études (Option X, GLID, Parcours X)
    description: str | None = None


@dataclass
class Prog:
    school: str
    code: str
    name: str
    cycle: str
    years: int
    degree: str
    languages: list[str]
    sources: list[str]                   # préfixes des fiches (sans -brochure.md / -admission.md / -curriculum.md)
    reqs: list[Req]
    specs: list[Spec] = field(default_factory=list)
    fees: tuple[int, int] | None = None  # (TND, EUR) frais de scolarité 1re année
    intro: str | None = None             # présentation quand la fiche n'a pas d'« Objectif »
    registration: bool = False           # droits d'inscription (800 TND / 800 EUR) publiés sans frais de scolarité
    subjects: bool = True                # False : la fiche ne détaille pas les matières (aucun plan d'études)


ISB_FILE_REVIEW = Req("entrance_exam", "Étude du dossier par la commission du master puis entretien de sélection ; "
                      "décision finale sur la base du dossier et de l'entretien.")


def _deadline(day: str, start: str | None = None) -> Req:
    """Date limite de la fiche ; une information à connaître, pas une condition facultative."""
    return Req("other", f"Date limite d'inscription : {day}" + (f" ; rentrée en {start}." if start else "."))


PREPA_REQ = Req("prior_diploma", "Diplôme du cycle préparatoire (MP, PC ou PT).", category="prerequisite",
                required="PREPA-INT", mandatory=False)

PROGRAMS: list[Prog] = [
    # ------------------------------------------------------------------ IIT
    Prog("IIT", "PREPA-INT", "Cycle Préparatoire aux Grandes Écoles d'Ingénieurs (MP1 / MP2)", "preparatory", 2,
         "Attestation de réussite du cycle préparatoire", ["fr", "en"], ["iit-cycle-preparatoire"],
         [Req("bac_series", "Baccalauréat scientifique : Mathématiques, Sciences expérimentales, Informatique ou Technique.",
              bac=BAC_SCIENTIFIC)], fees=(556, 234)),
    Prog("IIT", "ING-INFO", "Cycle Ingénieur en Génie Informatique", "engineering", 3,
         "Diplôme National d'Ingénieur en Génie Informatique", ["fr", "en"], ["iit-genie-informatique"],
         [PREPA_REQ,
          Req("prior_diploma", "Ou une Licence dans une spécialité éligible : sciences et technologies de l'information, "
              "ingénierie des systèmes d'information, informatique de gestion, mathématiques (appliquées), "
              "réseaux, systèmes embarqués et IoT, multimédia et web, électronique et électrotechnique, "
              "intelligence d'affaires, mathématiques et informatique…", category="prerequisite", mandatory=False),
          Req("other", "Accès également possible avec un Mastère.", mandatory=False)],
         specs=[Spec("Génie Logiciel et Informatique Décisionnelle (GLID)", labels=["GLID"]),
                Spec("Science de Données et Intelligence Artificielle (SDIA)", labels=["SDIA"]),
                Spec("Administration Réseaux et Sécurité Informatique (ARSI)", labels=["ARSI"])],
         fees=(778, 234)),
    Prog("IIT", "ING-GC", "Cycle Ingénieur en Génie Civil", "engineering", 3,
         "Diplôme National d'Ingénieur en Génie Civil", ["fr"], ["iit-genie-civil"],
         [PREPA_REQ,
          Req("prior_diploma", "Ou une Licence dans une spécialité éligible : maintenance industrielle, gestion ou logistique "
              "des systèmes industriels, mathématiques (appliquées), physique, physique et chimie, qualité, recherche "
              "opérationnelle, mathématiques et informatique, plasturgie, conception et fabrication mécaniques, "
              "mécanique et informatique industrielle, énergie et environnement…", category="prerequisite", mandatory=False),
          Req("other", "Accès également possible avec un Mastère.", mandatory=False)],
         specs=[Spec("Bâtiments", labels=["Option Bâtiments"]),
                Spec("Ponts et chaussées", labels=["Option Ponts et chaussées"]),
                Spec("Ouvrages maritimes", labels=["Option Ouvrages Maritimes"])],
         fees=(556, 234)),
    Prog("IIT", "ING-GP", "Cycle Ingénieur en Génie des Procédés", "engineering", 3,
         "Diplôme National d'Ingénieur en Génie des Procédés", ["fr"], ["iit-genie-des-procedes"],
         [PREPA_REQ,
          Req("prior_diploma", "Ou une Licence en génie des procédés industriels, génie chimique, procédés "
              "biotechnologiques, chimie industrielle, génie des procédés chimiques ou alimentaires.",
              category="prerequisite", mandatory=False),
          Req("other", "Accès également possible avec un Mastère.", mandatory=False)],
         specs=[Spec("Énergétique", labels=["Option Énergétique"]),
                Spec("Environnement", labels=["Option Environnement"]),
                Spec("Pétrole", labels=["Option Pétrole"]),
                Spec("Agroalimentaire", labels=["Option Agroalimentaire"])],
         fees=(611, 234)),
    Prog("IIT", "ING-GIND", "Cycle Ingénieur en Génie Industriel", "engineering", 3,
         "Diplôme National d'Ingénieur en Génie Industriel", ["fr"], ["iit-genie-industriel"],
         [PREPA_REQ,
          Req("prior_diploma", "Ou une Licence dans une spécialité éligible (liste à confirmer auprès de l'IIT).",
              category="prerequisite", mandatory=False),
          Req("other", "Accès également possible avec un Mastère.", mandatory=False)],
         specs=[Spec("Outils d'aide à la décision", labels=["Option Outils d'aide à la décision"]),
                Spec("Énergétique", labels=["Option Énergétique"])],
         fees=(611, 234)),
    Prog("IIT", "ING-GM", "Cycle Ingénieur en Génie Mécanique", "engineering", 3,
         "Diplôme National d'Ingénieur en Génie Mécanique", ["fr"], ["iit-genie-mecanique"],
         [PREPA_REQ,
          Req("prior_diploma", "Ou une Licence liée au génie mécanique : maintenance industrielle, électromécanique, "
              "conception et fabrication mécaniques, conception et production intégrées, plasturgie, mécatronique, "
              "construction métallique, matériaux, hydroélectromécanique, énergie, mécanique industrielle…",
              category="prerequisite", mandatory=False),
          Req("other", "Accès également possible avec un Mastère.", mandatory=False)],
         specs=[Spec("Industrie 4.0", labels=["Option Industrie 4.0"]),
                Spec("Mécatronique", labels=["Option Mécatronique"]),
                Spec("Énergie", labels=["Option Énergie"])],
         fees=(611, 234)),
    Prog("IIT", "LIC-INFO", "Licence en Informatique", "bachelor", 3, "Licence en Informatique", ["fr", "en"],
         [], [Req("bac_series", "Baccalauréat Mathématiques, Sciences expérimentales, Informatique, Économie et gestion "
                  "ou Technique.", bac=BAC_IIT_LICENCE)],
         specs=[Spec("Big Data et Analyse de données", sources=["iit-big-data-analyse-donnees"]),
                Spec("Génie Logiciel & Systèmes Intelligents", sources=["iit-genie-logiciel-systemes-intelligents"]),
                Spec("Réseaux et Cybersécurité", sources=["iit-licence-reseaux-cybersecurite"]),
                Spec("Systèmes Embarqués et Internet des Objets (IoT)", sources=["iit-systemes-embarques-iot"])],
         fees=(667, 189),
         intro="Licence en informatique de l'IIT déclinée en quatre parcours de spécialisation, en français ou en "
               "anglais : métiers du numérique, intelligence artificielle et apprentissage par projets, avec une "
               "passerelle vers le Cycle Ingénieur de l'IIT (accrédité EURO-INF Master)."),
    Prog("IIT", "LIC-MSI", "Licence en Mécatronique & Systèmes Intelligents", "bachelor", 3,
         "Licence en Mécatronique & Systèmes Intelligents", ["fr", "en"], ["iit-mecatronique-systemes-intelligents"],
         [Req("bac_series", "Baccalauréat scientifique : Mathématiques, Sciences expérimentales, Informatique ou Technique.",
              bac=BAC_SCIENTIFIC)], fees=(567, 167)),
    Prog("IIT", "LIC-SEIER", "Licence en Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)", "bachelor", 3,
         "Licence en Systèmes Électriques Intelligents & Énergies Renouvelables", ["fr", "en"], ["iit-seier"],
         [Req("bac_series", "Baccalauréat scientifique : Mathématiques, Sciences expérimentales, Informatique ou Technique.",
              bac=BAC_SCIENTIFIC)], fees=(567, 167)),
    Prog("IIT", "MS-IND40", "Mastère Industries 4.0", "master", 2, "Mastère Industries 4.0", ["fr"],
         ["iit-mastere-industries-4-0"],
         [Req("prior_diploma", "Être titulaire d'une Licence (spécialités acceptées à confirmer auprès de l'IIT).",
              category="prerequisite")], fees=(556, 234)),
    # ------------------------------------------------------------------ ISB
    Prog("ISB", "BBA", "Bachelor in Business Administration", "bachelor", 3, "Bachelor in Business Administration",
         ["en"], ["isb-bachelor-in-business-administration"],
         [Req("bac_series", "Baccalauréat (toutes sections).", bac=BAC_ALL),
          Req("skill", "Bons résultats en anglais et en mathématiques au baccalauréat, avec une bonne maîtrise de ces "
              "deux matières."),
          Req("entrance_exam", "Dossier examiné et validé par la commission d'admission du premier cycle."),
          _deadline("15 septembre", "septembre")]),
    Prog("ISB", "BBI", "Bachelor in Business Intelligence", "bachelor", 3, "Bachelor in Business Intelligence",
         ["en", "fr"], ["isb-bachelor-in-business-intelligence"],
         [Req("bac_series", "Baccalauréat (toutes sections).", bac=BAC_ALL),
          Req("skill", "Bons résultats en anglais et en mathématiques au baccalauréat, avec un bon niveau dans ces "
              "deux matières."),
          Req("entrance_exam", "Dossier examiné et validé par la commission d'admission du premier cycle."),
          _deadline("15 septembre", "septembre")]),
    Prog("ISB", "LIC-ECO", "Licence en Sciences Économiques : Business Economics", "bachelor", 3,
         "Licence en Sciences Économiques", ["fr"], ["isb-licence-business-economics"],
         [Req("bac_series", "Baccalauréat Économie et gestion, Mathématiques ou Sciences expérimentales.",
              bac=["Économie et gestion", "Mathématiques", "Sciences expérimentales"]),
          _deadline("15 septembre")]),
    Prog("ISB", "LIC-DA", "Licence Nationale en Droit des Affaires", "bachelor", 3, "Licence Nationale en Droit des Affaires",
         ["fr"], ["isb-national-license-in-business-law"],
         [Req("bac_series", "Baccalauréat (toutes sections).", bac=BAC_ALL),
          Req("document", "Pièces du dossier et étapes d'inscription : auprès du service des admissions de l'ISB ou en "
              "ligne sur www.isb.tn."),
          _deadline("15 septembre")]),
    Prog("ISB", "LIC-DP", "Licence Nationale en Droit Privé", "bachelor", 3, "Licence Nationale en Droit Privé", ["fr"],
         ["isb-national-license-in-private-law"],
         [Req("bac_series", "Baccalauréat (toutes sections).", bac=BAC_ALL),
          Req("document", "Pièces du dossier et étapes d'inscription : auprès du service des admissions de l'ISB ou en "
              "ligne sur www.isb.tn."),
          _deadline("15 septembre")]),
    Prog("ISB", "LIC-GEST", "Licence Nationale en Gestion", "bachelor", 3, "Licence Nationale en Gestion", ["fr"],
         ["isb-national-license-in-management"],
         [Req("bac_series", "Baccalauréat (toutes sections).", bac=BAC_ALL),
          Req("document", "Pièces du dossier et étapes d'inscription : auprès du service des admissions de l'ISB ou en "
              "ligne sur www.isb.tn."),
          _deadline("15 septembre")],
         specs=[Spec("Comptabilité", labels=["Parcours Comptabilité"]),
                Spec("Finance", labels=["Parcours Finance"]),
                Spec("Management", labels=["Parcours Management"]),
                Spec("Gestion des Ressources Humaines", labels=["Parcours Gestion des Ressources Humaines"]),
                Spec("Marketing", labels=["Parcours Marketing"]),
                Spec("Supply Chain Management", labels=["Parcours Supply Chain Management"])]),
    Prog("ISB", "MP-COMPTA", "Mastère Professionnel en Comptabilité", "master", 2, "Mastère Professionnel en Comptabilité",
         ["fr"], ["isb-master-accounting"],
         [Req("prior_diploma", "Être titulaire d'une licence en comptabilité.", category="prerequisite"),
          ISB_FILE_REVIEW, _deadline("16 septembre", "octobre")]),
    Prog("ISB", "MP-FIN", "Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière — option Finance Digitale",
         "master", 2, "Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière", ["fr"],
         ["isb-master-corporate-finance-financial-engineering"],
         [Req("prior_diploma", "Licence ou master en gestion, finance, comptabilité ou économie (ou diplôme équivalent).",
              category="prerequisite"),
          ISB_FILE_REVIEW, _deadline("16 septembre")],
         specs=[Spec("Finance Digitale")]),
    Prog("ISB", "MP-DM", "Mastère Professionnel en Digital Marketing", "master", 2, "Mastère Professionnel en Digital Marketing",
         ["fr"], ["isb-master-digital-marketing"],
         [Req("prior_diploma", "Licence ou master en gestion ou en ingénierie (ou diplôme équivalent).",
              category="prerequisite"),
          Req("skill", "Maîtrise du français et de l'anglais."),
          Req("entrance_exam", "Entretien de sélection ; dossier examiné par une commission d'universitaires et de "
              "professionnels."),
          Req("document", "Dossier : CV détaillé, relevés de notes, diplômes, justificatifs d'expériences, de stages et "
              "références."),
          _deadline("1er octobre", "octobre")]),
    Prog("ISB", "MP-DM-EN", "Master's Degree in Digital Marketing — English Track", "master", 2,
         "Master's Degree in Digital Marketing", ["en"], ["isb-master-digital-marketing-english"],
         [Req("prior_diploma", "Licence ou master en gestion ou en ingénierie (ou diplôme équivalent).",
              category="prerequisite"),
          Req("skill", "Maîtrise courante du français et de l'anglais."),
          Req("entrance_exam", "Entretien de sélection ; dossier examiné par une commission d'universitaires et de "
              "professionnels."),
          Req("document", "Dossier : CV détaillé, relevés de notes, diplômes, justificatifs d'expériences, de stages et "
              "références."),
          _deadline("1er octobre", "octobre")]),
    Prog("ISB", "MP-DA", "Master Professionnel Co-construit en Droit des Affaires", "master", 2,
         "Master Professionnel en Droit des Affaires", ["fr", "ar", "en"], ["isb-master-droit-des-affaires"],
         [Req("prior_diploma", "Entrée en 1re année : licence fondamentale ou appliquée, notamment en gestion, économie, "
              "droit privé ou droit public.", category="prerequisite"),
          Req("prior_diploma", "Entrée en 2e année : avoir validé la 1re année d'un master équivalent (sur étude du "
              "dossier).", category="prerequisite", mandatory=False),
          Req("entrance_exam", "Critères pédagogiques et entretien de sélection (parcours et projet professionnel)."),
          _deadline("1er octobre", "octobre")]),
    Prog("ISB", "MBA", "Master of Business Administration (MBA)", "master", 2, "Master of Business Administration",
         ["en"], ["isb-master-of-business-administration"],
         [Req("prior_diploma", "Licence ou master en gestion ou en ingénierie (ou diplôme équivalent).",
              category="prerequisite"),
          Req("skill", "Maîtrise courante du français et de l'anglais."),
          Req("entrance_exam", "Entretien de sélection ; dossier examiné par une commission d'universitaires et de "
              "professionnels."),
          Req("document", "Dossier : CV détaillé, relevés de notes, diplômes obtenus, expériences, références, stages "
              "et tout justificatif utile à la commission."),
          _deadline("1er octobre", "octobre")]),
    Prog("ISB", "MSC-FIN", "Master of Science in Finance", "master", 2, "Master of Science in Finance", ["en"],
         ["isb-msc-in-finance"],
         [Req("prior_diploma", "Licence ou master en gestion, finance ou comptabilité (ou diplôme équivalent).",
              category="prerequisite"),
          ISB_FILE_REVIEW, _deadline("1er octobre", "octobre")],
         specs=[Spec("Digital Finance")]),
]

# Établissements ajoutés après la migration 007 (déjà appliquée : elle ne doit plus changer).
PROGRAMS_2I2S: list[Prog] = [
    Prog("2I2S", "LIC-SI", "Licence Nationale en Sciences Infirmières", "bachelor", 3,
         "Licence Nationale en Sciences Infirmières", ["fr", "en"], ["2i2s-licence-sciences-infirmieres"],
         [Req("bac_series", "Baccalauréat Sciences expérimentales, Mathématiques ou Sport ; Lettres sous réserve d'une "
              "option ou d'un score en sciences ; baccalauréats internationaux également acceptés.",
              bac=["Sciences expérimentales", "Mathématiques", "Sport", "Lettres"]),
          Req("entrance_exam", "Étude du dossier, puis entretien individuel avec l'équipe enseignante sur le projet "
              "professionnel et la motivation."),
          Req("document", "Dossier : copie du baccalauréat (ou attestation de réussite), copie de la carte d'identité ou "
              "du passeport, photos d'identité récentes, certificat de capacité médicale (le cas échéant), bulletins "
              "des deux dernières années."),
          Req("other", "Frais de scolarité non publiés : à demander au service des admissions du 2I2S.",
              mandatory=False)]),
]

# ISA : la fiche décrit le cursus par année (crédits, parcours), sans liste de matières.
PROGRAMS_ISA: list[Prog] = [
    Prog("ISA", "DNA-ARCH", "Diplôme National d'Architecte", "master", 6,
         "Diplôme National d'Architecte (DNA) ; DPCEA à l'issue de la 2e année", [], ["isa-architecture"],
         [Req("prior_diploma", "Baccalauréat ; les sections acceptées ne sont pas précisées par l'ISA."),
          Req("document", "Dossier à déposer au service scolarité : copie de la pièce d'identité (CIN ou passeport), "
              "copie du diplôme du baccalauréat, relevé de notes de l'année du bac, 3 enveloppes, 3 photos et le "
              "règlement intérieur signé (à demander au service scolarité)."),
          Req("other", "Frais de scolarité non publiés : à demander au service scolarité de l'ISA.", mandatory=False)],
         registration=True, subjects=False),
]

# Anciennes spécialités de démonstration à retirer (les données réelles les remplacent).
OBSOLETE_SPECIALTIES = {"ING-INFO": ["Génie logiciel", "Data science et IA", "Réseaux et cybersécurité"]}


# ---------------------------------------------------------------------------------------------- lecture
def read(name: str) -> str:
    path = KB / f"{name}.md"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def clean(text: str) -> str:
    text = re.sub(r"\[cite:[^\]]*\]", "", text)
    text = re.sub(r"\[(https?://[^\]]+)\]", r"\1", text)
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"(?<!\w)\*([^*]+)\*(?!\w)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


BULLET = re.compile(r"^(\s*)(?:[-*]|\d+\.)\s+(.*)$")


def labelled(md: str, label: str) -> str | None:
    """Texte d'une puce « **Label :** … » (sous-puces comprises) ou d'une section « ### Label »."""
    lines = md.splitlines()
    pattern = re.compile(label, re.IGNORECASE)
    for i, line in enumerate(lines):
        m = BULLET.match(line)
        head = re.match(r"^\s*(?:[-*]|\d+\.)\s+\*\*([^*]+?)\s*:?\s*\*\*\s*:?\s*(.*)$", line)
        if m and head and pattern.search(head.group(1)):
            depth = len(m.group(1))
            parts = [head.group(2)]
            for nxt in lines[i + 1:]:
                sub = BULLET.match(nxt)
                if not nxt.strip():
                    break
                if sub and len(sub.group(1)) > depth:
                    parts.append(sub.group(2))
                    continue
                break
            text = _join(parts)
            return text or None
        h = re.match(r"^#{2,4}\s+(.*)$", line)
        if h and pattern.search(h.group(1)):
            parts = []
            for nxt in lines[i + 1:]:
                if re.match(r"^#{1,4}\s", nxt):
                    break
                if nxt.strip():
                    sub = BULLET.match(nxt)
                    parts.append(sub.group(2) if sub else nxt)
            text = _join(parts)
            return text or None
    return None


def _join(parts: list[str]) -> str:
    out = ""
    for part in (clean(p) for p in parts):
        if not part:
            continue
        if not out:
            out = part
        elif out.endswith(":"):
            out = f"{out} {part}"
        else:
            out = f"{out.rstrip('.;')} ; {part}" if not out.endswith((".", "!", "?")) else f"{out} {part}"
    return out


def presentation(prefix: str) -> str | None:
    md = read(f"{prefix}-brochure")
    parts = [labelled(md, r"^Objectifs?$|^Objective")]
    if not parts[0]:
        parts = [labelled(md, r"Présentation détaillée|Program Overview|Overview")]
    for label in (r"^Durée et organisation|^Organisation\b|^Organisation et langues",
                  r"^Modules et compétences|^Compétences clés|^Compétences acquises"):
        parts.append(labelled(md, label))
    text = " ".join(p for p in parts if p)
    return text or None


def careers(prefix: str) -> str | None:
    md = read(f"{prefix}-brochure")
    found = []
    for label in (r"débouch|^Target Roles|^Career|^Secteurs, métiers|^Principaux secteurs", r"^Academic Progression|poursuite"):
        text = labelled(md, label)
        if text and text not in found:
            found.append(text)
    return " ".join(found) or None


# ---------------------------------------------------------------------------------------------- plans d'études
@dataclass
class Row:
    year: int
    semester: int
    name: str
    credits: int | None
    group: str | None       # None = commun à la formation ; sinon étiquette de spécialité
    mandatory: bool = True


TABLE_LABEL = re.compile(r"^(\d)(?:re|e) année(?: \(([^)]+)\))? — S(\d+)(?: \(([^)]+)\))?$")


def subject_name(raw: str) -> str:
    name = clean(raw)
    name = re.sub(r"^\[[^\]]+\]\s*", "", name)
    name = re.sub(r"\s*\((?:GM|OP|UE)\s?\d[\w-]*\)$", "", name)
    return name[:150].strip(" .")


def parse_curriculum(prefix: str) -> tuple[list[Row], list[str]]:
    """Lignes datées (année + semestre) et modules sans semestre (affichés dans la présentation)."""
    md = read(f"{prefix}-curriculum")
    rows: list[Row] = []
    loose: list[str] = []
    year = semester = None
    group: str | None = None
    for line in md.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 2 or cells[0].startswith("---") or cells[0].startswith("Année"):
                continue
            m = TABLE_LABEL.match(cells[0])
            name = subject_name(cells[1])
            if not m:
                loose.append(name)
                continue
            credits = re.search(r"(\d+)\s*(?:crédits?|ECTS)", cells[2] if len(cells) > 2 else "")
            track, tag = m.group(2), m.group(4)
            grp, mandatory = track, True
            if tag and tag.lower() != "tronc commun":
                if tag == "Option":
                    mandatory = False
                else:
                    grp = tag
            rows.append(Row(int(m.group(1)), int(m.group(3)), name, int(credits.group(1)) if credits else None,
                            grp, mandatory))
            continue
        h2 = re.match(r"^## (\d)(?:re|e) année(?:\s+—\s+(.*))?$", line)
        if h2:
            year, semester = int(h2.group(1)), None
            label = (h2.group(2) or "").strip()
            group = label if label.startswith("Parcours") else None
            continue
        if line.startswith("## "):
            year = semester = None
            continue
        h3 = re.match(r"^### Semestre (\d+)", line)
        if h3:
            semester = int(h3.group(1))
            continue
        item = re.match(r"^[*-]\s+(.*)$", line)
        if item and "**" not in item.group(1):
            name = subject_name(item.group(1))
            if year and semester:
                rows.append(Row(year, semester, name, None, group))
            elif name and not line.startswith("*("):
                loose.append(name)
    return rows, loose


# ---------------------------------------------------------------------------------------------- SQL
def q(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return "ARRAY[" + ", ".join(q(v) for v in value) + "]::text[]" if value else "'{}'::text[]"
    return "'" + str(value).replace("'", "''") + "'"


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def build(programs: list[Prog] | None = None, header: str | None = None) -> str:
    programs = PROGRAMS if programs is None else programs
    out: list[str] = [HEADER if header is None else header]
    missing = [p for prog in programs for p in prog.sources + [s for sp in prog.specs for s in sp.sources]
               if not (KB / f"{p}-brochure.md").exists()]
    if missing:
        sys.exit(f"Fiches introuvables : {missing}")

    for prog in programs:
        main = prog.sources[0] if prog.sources else None
        rows, loose = parse_curriculum(main) if main and prog.subjects else ([], [])
        description = prog.intro or (presentation(main) if main else None) or prog.name
        if loose:
            description += " Matières au programme : " + ", ".join(dict.fromkeys(loose)) + "."
        outcome = careers(main) if main else None
        if not outcome and prog.specs:
            outcome = " ".join(f"{sp.name} : {careers(sp.sources[0])}" for sp in prog.specs
                               if sp.sources and careers(sp.sources[0]))
        out.append(f"\n-- {prog.school} {prog.code} " + "-" * max(4, 80 - len(prog.code)))
        out.append(
            "INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,\n"
            "                     teaching_languages, career_outcomes, is_active)\n"
            f"SELECT id, {q(prog.code)}, {q(prog.name)},\n       {q(description)},\n"
            f"       {q(prog.cycle)}, {prog.years}, {q(prog.degree)}, NULL, {q(prog.languages)},\n"
            f"       {q(outcome)}, true\n"
            f"FROM institution WHERE code = {q(prog.school)}\n"
            "ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,\n"
            "  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,\n"
            "  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,\n"
            "  career_outcomes = EXCLUDED.career_outcomes, is_active = true;")
        pid = f"(SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id " \
              f"WHERE i.code = {q(prog.school)} AND p.code = {q(prog.code)})"

        # Spécialités : celles des fiches, les autres de la formation sont désactivées.
        for spec in prog.specs:
            desc = spec.description
            if spec.sources:
                srows, sloose = parse_curriculum(spec.sources[0])
                desc = presentation(spec.sources[0]) or ""
                mods = sloose or [r.name for r in srows]
                if mods:
                    desc += " Matières : " + ", ".join(dict.fromkeys(mods)) + "."
                jobs = careers(spec.sources[0])
                if jobs:
                    desc += f" Débouchés : {jobs}"
            out.append(f"INSERT INTO specialty (program_id, name, description, is_active) VALUES ({pid}, {q(spec.name)}, "
                       f"{q(desc)}, true)\nON CONFLICT (program_id, name) DO UPDATE SET description = "
                       f"coalesce(EXCLUDED.description, specialty.description), is_active = true;")
        names = [s.name for s in prog.specs]
        out.append(f"UPDATE specialty SET is_active = false WHERE program_id = {pid}"
                   + (f" AND name <> ALL({q(names)})" if names else "") + ";")

        # Conditions, frais et paiements fictifs : archivés (jamais supprimés, l'historique reste).
        for table in ("admission_requirement", "tuition_fee", "payment_plan"):
            out.append(f"UPDATE {table} SET status = 'archived' WHERE program_id = {pid} AND status <> 'archived' "
                       "AND published_by_id IS NULL;")

        for pos, req in enumerate(prog.reqs, start=1):
            required = (f"(SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id "
                        f"WHERE i.code = {q(prog.school)} AND p.code = {q(req.required)})") if req.required else "NULL"
            out.append(
                "INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,\n"
                "  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)\n"
                f"VALUES ({pid}, {q(req.category)}, {q(req.kind)}, {q(req.description)}, "
                f"{q(req.bac) if req.bac else 'NULL'},\n  {required}, NULL, {q(req.mandatory)}, {pos}, 'published', "
                f"DATE {q(VALID_FROM)}, now());")

        fees = []
        if prog.fees:
            tnd, eur = prog.fees
            fees += [("tuition", 1, tnd, "TND", "Étudiants tunisiens. " + IIT_FEES_NOTE),
                     ("tuition", 1, eur, "EUR", "Étudiants internationaux. " + IIT_FEES_NOTE)]
        if prog.fees or prog.registration:
            fees += [("registration", None, 800, "TND", "Étudiants tunisiens, en supplément des frais de scolarité."),
                     ("registration", None, 800, "EUR", "Étudiants internationaux, en supplément des frais de scolarité.")]
        if fees:
            for fee_type, study_year, amount, currency, label in fees:
                out.append(
                    "INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,\n"
                    "  status, valid_from, valid_until, published_at)\n"
                    f"VALUES ({pid}, {q(YEAR)}, {q(study_year)}, {q(fee_type)}, {amount}, {q(currency)}, {q(label)},\n"
                    f"  'published', DATE {q(VALID_FROM)}, DATE {q(VALID_UNTIL)}, now());")

        out.extend(curriculum_sql(prog, pid, rows, main))
    return "\n".join(out) + "\n"


def curriculum_sql(prog: Prog, pid: str, rows: list[Row], source: str | None) -> list[str]:
    if not rows:
        return [f"UPDATE curriculum SET is_active = false WHERE program_id = {pid} AND academic_year = {q(YEAR)};"]
    by_label = {label: spec.name for spec in prog.specs for label in spec.labels}
    unknown = {r.group for r in rows if r.group and r.group not in by_label}
    if unknown:
        sys.exit(f"{prog.code} : étiquettes sans spécialité {sorted(unknown)}")
    groups: dict[str | None, list[Row]] = {}
    for r in rows:
        groups.setdefault(by_label.get(r.group) if r.group else None, []).append(r)

    codes: dict[str, str] = {}
    sql = [f"UPDATE curriculum SET is_active = false WHERE program_id = {pid} AND academic_year = {q(YEAR)};"]
    for r in rows:
        key = slug(r.name)
        if key not in codes:
            codes[key] = f"{prog.code}-{len(codes) + 1:03d}"
            sql.append(f"INSERT INTO subject (code, name) VALUES ({q(codes[key])}, {q(r.name)}) "
                       "ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;")

    plan = source.split("-", 1)[0].upper() if source else prog.school
    for spec_name, items in groups.items():
        spec = ("NULL" if spec_name is None else
                f"(SELECT id FROM specialty WHERE program_id = {pid} AND name = {q(spec_name)})")
        label = ("Tronc commun" if spec_name is None else f"Parcours {spec_name}") + \
                f" — plan d'études officiel {plan} (base de connaissances)"
        if spec_name is not None and None in groups:
            label += " ; s'ajoute au tronc commun de la formation"
        cur = (f"(SELECT id FROM curriculum WHERE program_id = {pid} AND specialty_id IS NOT DISTINCT FROM {spec} "
               f"AND academic_year = {q(YEAR)} AND is_active)")
        sql.append(
            "INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)\n"
            f"SELECT {pid}, {spec}, {q(YEAR)},\n"
            f"  coalesce((SELECT max(version) FROM curriculum WHERE program_id = {pid}\n"
            f"            AND specialty_id IS NOT DISTINCT FROM {spec} AND academic_year = {q(YEAR)}), 0) + 1,\n"
            f"  {q(label)}, true;")
        values = []
        seen = set()
        for r in items:
            key = (codes[slug(r.name)], r.semester)
            if key in seen:
                continue
            seen.add(key)
            values.append(f"({q(key[0])}, {r.year}, {r.semester}, {q(r.credits)}, {q(r.mandatory)})")
        sql.append(
            "INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)\n"
            f"SELECT {cur}, s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES\n  "
            + ",\n  ".join(values)
            + "\n) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;")
    return sql


HEADER = f"""-- =====================================================================
-- 007 - Catalogue OFFICIEL (remplace le catalogue de demonstration)
--
-- GENERE par scripts/build_official_catalog.py a partir de data/knowledge_base : ne pas modifier
-- a la main ; corriger le script ou les fiches puis regenerer (avant application uniquement).
--
-- * formations IIT et ISB, specialites/parcours, presentation et debouches ;
-- * conditions d'admission publiees (sans annee : valables tant qu'elles ne sont pas modifiees) ;
-- * frais IIT {YEAR} (tarif national TND et international EUR, droits d'inscription 800) ;
--   l'ISB ne publie pas ses frais : aucun montant n'est invente ;
-- * plans d'etudes {YEAR} quand la fiche donne le semestre de chaque matiere ;
-- * les lignes fictives (frais, conditions, paiements, specialites) sont archivees ou
--   desactivees, jamais supprimees : les preinscriptions existantes restent valides.
-- Pas de BEGIN/COMMIT : app.db.migrate execute ce fichier dans une transaction.
-- =====================================================================

INSERT INTO institution (code, name) VALUES
  ('IIT', 'Institut International de Technologie'),
  ('ISB', 'International School of Business')
ON CONFLICT (code) DO NOTHING;

-- Un tarif national (TND) et un tarif international (EUR) peuvent coexister.
DROP INDEX IF EXISTS tuition_fee_key;
CREATE UNIQUE INDEX tuition_fee_key ON tuition_fee
  (program_id, academic_year, fee_type, coalesce(study_year, 0), currency)
  WHERE status <> 'archived';

-- Brouillon de demonstration 2027-2028 (8 100 TND fictifs).
UPDATE tuition_fee SET status = 'archived'
 WHERE status = 'draft' AND published_by_id IS NULL AND description = 'Projet de tarif 2027-2028 (non publié)';
"""


HEADER_2I2S = """-- =====================================================================
-- 012 - Catalogue OFFICIEL du 2I2S (Institut International des Sciences de Sante)
--
-- GENERE par scripts/build_official_catalog.py 012 a partir de data/knowledge_base : ne pas
-- modifier a la main ; corriger le script ou les fiches puis regenerer (avant application uniquement).
--
-- * Licence Nationale en Sciences Infirmieres : presentation, debouches, conditions d'admission
--   publiees et plan d'etudes (semestre de chaque matiere) ;
-- * le 2I2S ne publie pas ses frais : aucun montant n'est invente.
-- L'etablissement est cree par la migration 011.
-- Pas de BEGIN/COMMIT : app.db.migrate execute ce fichier dans une transaction.
-- =====================================================================
"""

HEADER_ISA = f"""-- =====================================================================
-- 013 - Catalogue OFFICIEL de l'ISA (International School of Architecture, section de l'IIT)
--
-- GENERE par scripts/build_official_catalog.py 013 a partir de data/knowledge_base : ne pas
-- modifier a la main ; corriger le script ou les fiches puis regenerer (avant application uniquement).
--
-- * Diplome National d'Architecte (6 ans, DPCEA apres 2 ans) : presentation, debouches et
--   conditions d'admission publiees ;
-- * droits d'inscription {YEAR} (800 TND / 800 EUR) ; frais de scolarite non publies : aucun
--   montant n'est invente ;
-- * pas de plan d'etudes : la fiche ne donne pas les matieres, seulement les annees.
-- L'etablissement est cree par la migration 011.
-- Pas de BEGIN/COMMIT : app.db.migrate execute ce fichier dans une transaction.
-- =====================================================================
"""

TARGETS = {
    "007": (PROGRAMS, HEADER, OUT),
    "012": (PROGRAMS_2I2S, HEADER_2I2S, ROOT / "migrations" / "012_catalog_2i2s.sql"),
    "013": (PROGRAMS_ISA, HEADER_ISA, ROOT / "migrations" / "013_catalog_isa.sql"),
}


if __name__ == "__main__":
    programs, header, path = TARGETS[sys.argv[1] if len(sys.argv) > 1 else "007"]
    path.write_text(build(programs, header), encoding="utf-8", newline="\n")
    print(f"Écrit : {path.relative_to(ROOT)}")
