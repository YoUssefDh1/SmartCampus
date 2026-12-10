"""Orientation du candidat : profil, comparaison aux conditions publiées, recommandations.

Informations demandées, une question à la fois et dans cet ordre :
1. niveau d'études : baccalauréat, cycle préparatoire, licence, master ou cycle ingénieur ;
2. diplôme : section du bac, section de prépa (MP, PC, PT…) ou spécialité de la licence,
   du master ou du diplôme d'ingénieur ;
3. domaine qui l'attire (informatique, gestion, droit, santé…) ;
4. objectif professionnel (facultatif : « je ne sais pas » est accepté).

Ce qui est déjà connu n'est pas redemandé : réponses précédentes, message de départ
(« j'ai un bac math et j'aime l'informatique, que me conseillez-vous ? ») et profil du
candidat connecté.

Le profil complet est comparé aux conditions d'admission PUBLIÉES (catalogue officiel, comme
pour les autres outils) : niveau d'entrée, sections du bac acceptées, sections de prépa,
spécialités de licence. Chaque recommandation dit pourquoi elle est proposée, et les formations
du domaine qui ne conviennent pas sont citées avec la raison.

Tout est écrit par le Backend, sans LLM : rien n'est inventé. La décision d'admission reste
celle de l'école, et la réponse le rappelle. Pour un candidat connecté, les recommandations
sont enregistrées (table recommendation, statut « proposed ») pour l'équipe de l'école.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from app.agents import tools
from app.agents.tools import ToolContext, ToolResult
from app.services import programs_service, tuition_admission_service

logger = logging.getLogger(__name__)

TOOL_NAME = "recommander_formations"
MAX_RECOMMENDED = 3
MAX_EXCLUDED = 4
MAX_QUOTE = 170
MAX_ATTEMPTS = 2  # réponse incomprise deux fois : la question est passée

PROFILE_KEYS = ("level", "series", "section", "speciality", "domains", "goals")
EMPTY = {"level": "", "series": "", "section": "", "speciality": "", "domains": [], "goals": ""}


# --------------------------------------------------------------------------- niveaux

LEVEL_RANK = {"bac": 1, "prepa": 2, "licence": 3, "master": 4, "ingenieur": 4}
LEVEL_LABELS = {
    "bac": ("baccalauréat", "baccalaureate"),
    "prepa": ("cycle préparatoire", "preparatory cycle"),
    "licence": ("licence", "bachelor's degree"),
    "master": ("master", "master's degree"),
    "ingenieur": ("cycle ingénieur", "engineering cycle"),
}
ENTRY_LABELS = {
    "bac": ("le baccalauréat", "the baccalaureate"),
    "prepa": ("le cycle préparatoire", "the preparatory cycle"),
    "licence": ("une licence", "a bachelor's degree"),
    "master": ("un master", "a master's degree"),
}
# Du plus avancé au moins avancé : « je suis en licence après un bac math » -> licence.
_LEVEL_WORDS = (
    ("prepa", r"cycles? preparatoires?|\bprepas?\b|preparatory"),
    ("ingenieur", r"cycle (?:d )?ingenieurs?|diplome d ingenieur|\bingenieurs?\b|"
                  r"engineering (?:cycle|degree|school|student)"),
    ("master", r"\bmasters?\b|\bmasteres?\b|\bm1\b|\bm2\b"),
    ("licence", r"\blicences?\b|\bbachelors?\b|\bundergraduate\b|\bl1\b|\bl2\b|\bl3\b"),
    ("bac", r"\bbac\b|\bbaccalaureat\b|\bbaccalaureate\b|\bterminale\b|high school|\blycee\b|\bbachelier\w*"),
)
# Hors question sur le niveau, il faut un contexte : « j'ai un bac », « je suis en licence »,
# « après mon bac ». « Je veux faire un master » est un projet, pas un niveau.
_LEVEL_CONTEXT = (r"\b(?:j ai|je suis|je prepare|je passe|je fais|je termine|apres|titulaire|diplomee?|"
                  r"etudiante?|eleve|avec|i have|i m|i am|after|i finished|i got|graduated|nouvelle?)")
_LEVEL_FILLER = (r"(?:en|au|a|la|le|l|un|une|mon|ma|d|de|du|des|the|an|my|in|\d+\w*|premiere|deuxieme|"
                 r"troisieme|derniere|annee|year|first|second|third|final|cycle|classe|classes|section|"
                 r"obtenu|eu|fini|termine|reussi|passe|actuellement|currently|doing|deja|already)")


# --------------------------------------------------------------------------- diplômes

SERIES = (
    ("Mathématiques", r"\bmaths?\b|\bmathematiques?\b|\bmathematics\b"),
    ("Sciences expérimentales", r"\bsciences? exp\w*|\bsc exp\w*|\bexp\b|\bexperimental\w*"),
    ("Technique", r"\bsciences? techniques?\b|\btechniques?\b|\btechnical\b|\btech\b"),
    ("Informatique", r"\bsciences? (?:de l )?informatique\b|\binformatique\b|\binfo\b|\bcomputer science\b"),
    ("Économie et gestion", r"\beco\w* (?:et )?gestion\b|\beco\b|\beconomie\b|\beconomics\b|\beg\b"),
    ("Lettres", r"\blettres?\b|\blitteraires?\b|\barts\b|\bliterature\b"),
    ("Sport", r"\bsports?\b"),
)
# Les conditions publiées écrivent la même section de deux façons.
_SERIES_ALIASES = {"Sciences techniques": "Technique"}
_BAC_PREFIX = r"\bbac(?:calaureate?)?\s+(?:(?:en|in|section|de|d|serie|filiere|option|s)\s+)*"
_SECTION = r"(mp|pc|pt|bg|bt)\d?\b"
_SECTION_PREFIX = r"\b(?:prepas?|preparatoires?|section)\s+(?:(?:en|section|de|d|filiere|integree?)\s+)*"
_PUBLISHED_SECTIONS = re.compile(r"\b(MP|PC|PT|BG|BT)\b")

_SPECIALITY = re.compile(
    r"(?:j['’]ai|je suis|je pr[ée]pare|je fais|titulaire|dipl[oô]m[ée]e?|[ée]tudiante?|avec|apr[èe]s|"
    r"i have|i am|i['’]m|after|i got)\b[^,.;!?]{0,25}?"
    r"\b(?:licence|license|bachelor|master|mast[eè]re|dipl[oô]me d['’ ]?ing[ée]nieur|ing[ée]nieur)s?"
    r"(?:\s+(?:(?:fondamentale|appliqu[ée]e|professionnelle|nationale|en|de|du|des|in|of|"
    r"sp[ée]cialit[ée]|option)\b|d['’]|:))+\s*([^\W\d_][^,.;!?()\n]{2,60})",
    re.IGNORECASE,
)
_SPECIALITY_LEAD = re.compile(
    r"^(?:(?:(?:c['’]est|ma|mon|une?|la|le|en|de|du|des|sp[ée]cialit[ée]|option|parcours|"
    r"licence|license|bachelor|master|mast[eè]re|fondamentale|appliqu[ée]e|professionnelle|"
    r"nationale|in|of|a|an|my)\b|l['’]|d['’])\s*)+",
    re.IGNORECASE,
)
_CUT = re.compile(r"\s+(?:et|and|mais|but|je|j['’]|que|qu['’]|avec|à|au|aux|chez|at|pour|car|donc|puis|"
                  r"ou|or)\b.*$", re.IGNORECASE)


# --------------------------------------------------------------------------- domaines

@dataclass(frozen=True)
class Domain:
    label: str
    label_en: str
    stems: tuple[str, ...] = ()     # début de mot : « informati » -> informatique, informaticien
    words: tuple[str, ...] = ()     # mot exact (trop court pour un début de mot)
    phrases: tuple[str, ...] = ()   # plusieurs mots


ENGINEERING = "Ingénierie"
DOMAINS = (
    Domain("Informatique", "Computer science",
           ("informati", "logiciel", "programmat", "programmeur", "developpe", "data", "donnee", "cyber",
            "reseau", "numerique", "software", "computer", "coding", "codage", "codeur", "hacker", "devops",
            "cloud"),
           # Pas « ai » ni « it » : « j'ai » devient « j ai », et « it » est un pronom anglais.
           ("ia", "info", "code", "web", "dev"),
           ("intelligence artificielle", "business intelligence", "artificial intelligence")),
    Domain("Gestion et commerce", "Business and management",
           ("gestion", "manag", "business", "commerc", "marketing", "entrepr", "vente"),
           ("rh", "sales")),
    Domain("Économie et finance", "Economics and finance",
           ("econom", "financ", "comptab", "banqu", "bancai", "bours", "audit", "fiscal", "account",
            "banking", "assuranc")),
    Domain("Droit", "Law",
           ("droit", "juridi", "jurist", "avocat", "notair", "magistr", "huissier", "legal", "lawyer"),
           ("law",)),
    Domain("Génie civil", "Civil engineering",
           ("civil", "construct", "batiment", "chantier"),
           ("btp",), ("travaux publics",)),
    Domain("Industrie et mécanique", "Industry and mechanics",
           ("industri", "mecani", "mecatron", "electromeca", "robot", "automati", "maintenanc", "procede",
            "chimi", "logisti", "productique", "manufactur", "mechanic")),
    Domain("Énergie et électricité", "Energy and electricity",
           ("electri", "energ", "electroni", "renouvel", "solaire", "photovolt")),
    Domain("Santé", "Health",
           ("sante", "infirmi", "soin", "medec", "medic", "paramedic", "hopita", "nurs", "health"),
           (), ("sage femme",)),
    Domain("Architecture", "Architecture",
           ("architect", "urbanis", "decorat"),
           (), ("design d interieur", "interior design")),
    # Côté formations : les cycles ingénieurs et la prépa qui y mène (pas les mots du nom :
    # « Ingénierie financière » n'est pas une école d'ingénieurs).
    Domain(ENGINEERING, "Engineering", ("ingenier", "ingenieur", "engineer", "genie")),
)
DOMAIN_BY_LABEL = {domain.label: domain for domain in DOMAINS}


def _matches_domain(domain: Domain, plain: str) -> bool:
    words = plain.split()
    padded = f" {plain} "
    return (any(f" {phrase} " in padded for phrase in domain.phrases)
            or any(word in domain.words for word in words)
            or any(word.startswith(stem) for word in words for stem in domain.stems))


def parse_domains(plain: str) -> list[str]:
    """Domaines cités dans un texte déjà normalisé (« genie civil » -> Génie civil)."""
    found = [domain.label for domain in DOMAINS if _matches_domain(domain, plain)]
    if len(found) > 1 and ENGINEERING in found:
        found.remove(ENGINEERING)  # « génie civil » : le domaine précis suffit
    return found


# --------------------------------------------------------------------------- lecture des réponses

_SKIP = re.compile(
    r"(?:non|no|nope|rien|aucun|aucune|aucune idee|pas d idee|pas encore|je ne sais pas|je sais pas|"
    r"j sais pas|chai pas|chais pas|ne sais pas|sais pas|pas sur|pas sure|peu importe|n importe|"
    r"indifferent|passer|passe|skip|pass|none|nothing|i don t know|i dont know|not sure|no idea|"
    r"ma na3rech|ma naarech|manarech|la)(?: encore| vraiment| trop| merci| du tout| yet)*"
)
_GOAL = re.compile(
    r"(?:devenir|je veux [eê]tre|je voudrais [eê]tre|j['’]aimerais [eê]tre|travailler (?:dans|comme|en|chez)|"
    r"m[ée]tier (?:de|d['’])|mon objectif (?:est |c['’]est )?(?:de |d['’])?|become|work (?:in|as)|"
    r"career in)\s*[^,.;:!?\n]{3,80}",
    re.IGNORECASE,
)
_GOAL_LEAD = re.compile(r"^mon objectif (?:est |c['’]est )?(?:de |d['’])?", re.IGNORECASE)
_GOAL_STOP = {"devenir", "travailler", "dans", "comme", "metier", "metiers", "veux", "voudrais", "aimerais",
              "etre", "faire", "plus", "tard", "avoir", "carriere", "domaine", "secteur", "poste", "emploi",
              "objectif", "become", "work", "career", "want", "would", "like", "avec", "pour", "bien",
              "bonne", "leur", "grand", "grande", "chez", "quelque", "chose", "plutot", "aussi", "travail"}


def is_skip(message: str) -> bool:
    """« je ne sais pas », « non », « passer » : la question facultative est passée."""
    return _SKIP.fullmatch(tools._plain(message)) is not None


def _parse_level(plain: str, awaiting: bool) -> tuple[str | None, str]:
    """(niveau, texte reconnu)."""
    for level, pattern in _LEVEL_WORDS:
        if awaiting:
            match = re.search(pattern, plain)
        else:
            match = re.search(rf"{_LEVEL_CONTEXT}(?:\s+{_LEVEL_FILLER}){{0,4}}\s+(?:{pattern})", plain)
        if match:
            return level, match.group(0)
    return None, ""


def _parse_series(plain: str, awaiting: bool) -> tuple[str | None, str]:
    found: list[tuple[int, str, str]] = []
    for label, pattern in SERIES:
        match = re.search(pattern if awaiting else _BAC_PREFIX + f"(?:{pattern})", plain)
        if match:
            found.append((match.start(), label, match.group(0)))
    if not found:
        return None, ""
    _, label, text = min(found)
    return label, text


def _parse_section(plain: str, awaiting: bool) -> tuple[str | None, str]:
    match = re.search(rf"\b{_SECTION}" if awaiting else _SECTION_PREFIX + _SECTION, plain)
    return (match.group(1).upper(), match.group(0)) if match else (None, "")


def _clean(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text).strip(" .,;:!-–—'’\"«»")
    return text[:limit].rstrip()


def _parse_speciality(lowered: str) -> tuple[str | None, str]:
    match = _SPECIALITY.search(lowered)
    if not match:
        return None, lowered
    speciality = _clean(_CUT.sub("", match.group(1)), 60)
    rest = lowered[:match.start()] + " " + lowered[match.end():]
    return (speciality if len(speciality) >= 3 else None), rest


def _free_speciality(lowered: str) -> str | None:
    text = _clean(_CUT.sub("", _SPECIALITY_LEAD.sub("", lowered.strip())), 60)
    return text if re.search(r"[^\W\d_]{3,}", text) else None


def _parse_goal(message: str) -> str | None:
    match = _GOAL.search(message)
    if not match:
        return None
    goal = _clean(_GOAL_LEAD.sub("", re.split(r"\s+(?:mais|but)\s+", match.group(0))[0]), 150)
    return goal or None


def _answerable(message: str) -> bool:
    """Une vraie réponse (pas « ok », « merci » ni une question)."""
    plain = tools._plain(message)
    return (not tools._looks_like_a_question(message) and not tools._FILLER.match(plain)
            and re.search(r"[^\W\d_]{3,}", message) is not None)


def read_answer(message: str, awaiting: str | None, profile: dict[str, Any]) -> dict[str, Any]:
    """Valeurs du profil reconnues dans le message (seulement ce qui y figure)."""
    updates: dict[str, Any] = {}
    lowered = message.casefold()
    plain = tools._plain(message)

    level, level_text = _parse_level(plain, awaiting == "level")
    if level:
        updates["level"] = level

    if awaiting == "speciality":
        speciality, _ = _parse_speciality(lowered)
        speciality = speciality or (_free_speciality(lowered) if _answerable(message) else None)
        if speciality and not is_skip(message):
            updates["speciality"] = speciality
        rest = ""  # la spécialité actuelle n'est pas le domaine souhaité
    else:
        speciality, rest = _parse_speciality(lowered)
        if speciality:
            updates["speciality"] = speciality

    # Section avant niveau : « j'ai un bac math » -> la section a besoin du mot « bac ».
    rest_plain = tools._plain(rest)
    series, series_text = _parse_series(rest_plain, awaiting == "series")
    if series:
        updates["series"] = series
        rest_plain = rest_plain.replace(series_text, " ", 1)
    section, section_text = _parse_section(rest_plain, awaiting == "section")
    if section:
        updates["section"] = section
        rest_plain = rest_plain.replace(section_text, " ", 1)
    if level_text:
        rest_plain = rest_plain.replace(level_text, " ", 1)  # « cycle ingénieur » n'est pas un domaine

    # Une nouvelle demande peut changer de domaine ; en cours de parcours, seule la réponse
    # à la question du domaine le fait (« devenir développeur » ne remplace pas « gestion »).
    if awaiting in (None, "domains") or "domains" not in profile:
        domains = parse_domains(rest_plain)
        if domains:
            updates["domains"] = domains

    goal = _parse_goal(message)
    if goal is None and awaiting == "goals" and _answerable(message) and not is_skip(message):
        goal = _clean(message, 150)
    if goal:
        updates["goals"] = goal
    return updates


# --------------------------------------------------------------------------- questions

def _diploma_key(level: str) -> str:
    return {"bac": "series", "prepa": "section"}.get(level, "speciality")


def next_missing(profile: dict[str, Any]) -> str | None:
    if "level" not in profile:
        return "level"
    if profile["level"] and _diploma_key(profile["level"]) not in profile:
        return _diploma_key(profile["level"])
    for key in ("domains", "goals"):
        if key not in profile:
            return key
    return None


def question(field_name: str, profile: dict[str, Any], language: str) -> str:
    english = language == "en"
    if field_name == "level":
        return ("What is your current level of study: baccalaureate (or final year of high school), "
                "preparatory cycle, bachelor's degree, master's degree or engineering cycle?" if english else
                "Quel est votre niveau d'études actuel : baccalauréat (ou terminale), cycle préparatoire, "
                "licence, master ou cycle ingénieur ?")
    if field_name == "series":
        names = ", ".join(label for label, _ in SERIES[:-1]) + (" or " if english else " ou ") + SERIES[-1][0]
        return (f"Which baccalaureate section: {names}?" if english
                else f"Quelle est votre section du bac : {names} ?")
    if field_name == "section":
        return ("Which preparatory section are you in (MP, PC, PT, BG…)?" if english
                else "Quelle est votre section de cycle préparatoire (MP, PC, PT, BG…) ?")
    if field_name == "speciality":
        diploma = LEVEL_LABELS.get(profile.get("level") or "licence", LEVEL_LABELS["licence"])
        return (f"What is the specialty of your {diploma[1]} (for example: business computing, accounting, "
                "mechanical engineering)?" if english else
                f"Quelle est la spécialité de votre {diploma[0]} (par exemple : informatique de gestion, "
                "comptabilité, génie mécanique) ?")
    if field_name == "domains":
        names = [domain.label_en if english else domain.label for domain in DOMAINS if domain.label != ENGINEERING]
        return (f"Which field interests you most? For example: {', '.join(names)}." if english
                else f"Quel domaine vous attire le plus ? Par exemple : {', '.join(names)}.")
    return ("Do you have a career goal or a job in mind? You can also answer \"I don't know\"." if english
            else "Avez-vous un objectif professionnel ou un métier en tête ? Vous pouvez aussi répondre "
                 "« je ne sais pas ».")


def short_question(workflow_state: dict, language: str) -> str:
    """Question en attente, pour le rappel ajouté après une autre question."""
    state = workflow_state.get(tools.ORIENTATION_STATE)
    if not isinstance(state, dict) or not state.get("awaiting"):
        return ""
    lead = "To continue your orientation: " if language == "en" else "Pour continuer votre orientation : "
    return lead + question(state["awaiting"], state, language)


def _domain_names(labels: list[str], english: bool) -> str:
    return ", ".join(DOMAIN_BY_LABEL[label].label_en if english and label in DOMAIN_BY_LABEL else label
                     for label in labels)


def _summary(values: dict[str, Any], language: str) -> list[str]:
    english = language == "en"
    parts = []
    level = values.get("level")
    if level and values.get("series") and level == "bac":
        parts.append(f"baccalaureate {values['series']}" if english else f"bac {values['series']}")
    elif level and values.get("section") and level == "prepa":
        parts.append(f"preparatory cycle {values['section']}" if english else f"prépa {values['section']}")
    elif level:
        parts.append(LEVEL_LABELS[level][1 if english else 0])
        if values.get("speciality") and level not in {"bac", "prepa"}:
            parts.append(f"specialty: {values['speciality']}" if english else f"spécialité : {values['speciality']}")
    elif values.get("series"):
        parts.append(f"section {values['series']}")
    elif values.get("speciality"):
        parts.append(f"specialty: {values['speciality']}" if english else f"spécialité : {values['speciality']}")
    if values.get("domains"):
        parts.append(("field: " if english else "domaine : ") + _domain_names(values["domains"], english))
    if values.get("goals"):
        parts.append(("goal: " if english else "objectif : ") + values["goals"])
    return parts


# --------------------------------------------------------------------------- comparaison

@dataclass
class Offer:
    """Formation du catalogue avec ses conditions d'admission publiées."""

    id: UUID
    code: str
    name: str
    school: str
    cycle: str
    career_outcomes: str
    requirements: list[Any]
    domains: set[str] = field(default_factory=set)
    leads_to: list["Offer"] = field(default_factory=list)  # prépa -> cycles ingénieurs

    @property
    def inherited(self) -> set[str]:
        return set().union(*(offer.domains for offer in self.leads_to)) if self.leads_to else set()


@dataclass
class Verdict:
    offer: Offer
    status: str                      # ok, check (à vérifier) ou no
    reasons: list[str]
    score: int = 0
    goal_quote: str | None = None
    used: list[str] = field(default_factory=list)  # conditions comparées (identifiants)


def build_offers(programs: list[Any], requirements: dict[Any, list[Any]]) -> list[Offer]:
    offers = []
    for program in programs:
        offer = Offer(id=program.id, code=program.code, name=program.name, school=program.school,
                      cycle=program.cycle if isinstance(program.cycle, str) else program.cycle.value,
                      career_outcomes=program.career_outcomes or "",
                      requirements=list(requirements.get(program.id, [])))
        plain = tools._plain(program.name)
        offer.domains = {domain.label for domain in DOMAINS
                         if domain.label != ENGINEERING and _matches_domain(domain, plain)}
        if offer.cycle in {"engineering", "preparatory"}:
            offer.domains.add(ENGINEERING)
        offers.append(offer)
    by_id = {offer.id: offer for offer in offers}
    for offer in offers:
        for requirement in offer.requirements:
            target = by_id.get(requirement.required_program_id)
            if target is not None and target is not offer and offer not in target.leads_to:
                target.leads_to.append(offer)
    return offers


def load_offers(conn: psycopg.Connection) -> list[Offer]:
    """Catalogue public et conditions officielles (publiées et en vigueur), comme les autres outils."""
    programs = programs_service.list_programs(conn, size=200).items
    requirements = {program.id: tuition_admission_service.official_admission_requirements(conn, program.id)
                    for program in programs}
    return build_offers(programs, requirements)


def _entries(offer: Offer, prepa_ids: set) -> dict[str, list[Any]]:
    """Niveaux d'entrée publiés -> conditions correspondantes."""
    entries: dict[str, list[Any]] = {}
    for requirement in offer.requirements:
        if requirement.kind not in {"bac_series", "prior_diploma", "minimum_average", "other"}:
            continue
        text = tools._plain(requirement.description)
        levels = set()
        if requirement.kind == "bac_series" or re.search(r"\bbaccalaureat\b|\bbac\b", text):
            levels.add("bac")
        if requirement.required_program_id in prepa_ids or re.search(r"cycle preparatoire|\bprepa\b", text):
            levels.add("prepa")
        if re.search(r"\blicences?\b", text):
            levels.add("licence")
        if re.search(r"\bmasters?\b|\bmasteres?\b", text):
            levels.add("master")
        for level in levels:
            entries.setdefault(level, []).append(requirement)
    return entries


_FALLBACK_ENTRIES = {"bachelor": {"bac"}, "preparatory": {"bac"}, "engineering": {"prepa", "licence"},
                     "master": {"licence"}}


def _entry_for(level: str, entries: set[str], cycle: str) -> str | None:
    if level in entries:
        return level
    if cycle == "master" and LEVEL_RANK[level] >= LEVEL_RANK["licence"]:
        # Un master accepte un diplôme supérieur (« licence ou diplôme équivalent »).
        lower = [entry for entry in entries if entry != "bac" and LEVEL_RANK[entry] <= LEVEL_RANK[level]]
        return max(lower, key=LEVEL_RANK.get) if lower else None
    return None


def _join(items: list[str], english: bool) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + (" or " if english else " ou ") + items[-1]


def _quote(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= MAX_QUOTE else text[:MAX_QUOTE].rsplit(" ", 1)[0] + "…"


_SPEC_GENERIC = {"licence", "licences", "master", "masters", "mastere", "diplome", "equivalent", "acces",
                 "possible", "egalement", "titulaire", "etre", "specialite", "specialites", "eligible",
                 "eligibles", "acceptee", "acceptees", "confirmer", "aupres", "liste", "fondamentale",
                 "appliquee", "notamment", "entree", "annee", "avoir", "valide", "validee", "ingenierie",
                 "dans", "une", "avec", "precisees", "precise", "sciences", "science", "liee", "lies"}


def _content_words(text: str) -> set[str]:
    return {word for word in tools._plain(text).split() if len(word) >= 4 and word not in _SPEC_GENERIC}


def _words_match(left: set[str], right: set[str]) -> bool:
    return any(a.startswith(b[:6]) or b.startswith(a[:6]) for a in left for b in right)


def _check_bac(rows: list[Any], series: str | None, english: bool) -> tuple[str, list[str]]:
    lists = [row for row in rows if row.accepted_bac_series]
    reasons = []
    if not lists:
        status = "check"
        reasons.append((f"Published requirement: “{_quote(rows[0].description)}”" if english
                        else f"Condition publiée : « {_quote(rows[0].description)} »"))
    else:
        accepted = list(dict.fromkeys(_SERIES_ALIASES.get(name, name)
                                      for row in lists for name in row.accepted_bac_series))
        if not series:
            status = "check"
            reasons.append(("Accepted baccalaureate sections: " if english else "Sections du bac acceptées : ")
                           + ", ".join(accepted) + ".")
        elif _SERIES_ALIASES.get(series, series) in accepted:
            status = "ok"
            reasons.append(f"Your baccalaureate section ({series}) is accepted." if english
                           else f"Votre bac {series} fait partie des sections acceptées.")
        else:
            return "no", [(f"reserved for these baccalaureate sections: {', '.join(accepted)}" if english
                           else f"réservée aux bacs {', '.join(accepted)}")]
    minimum = [row.min_average for row in rows if row.min_average is not None]
    if minimum:
        value = tools._grade(max(minimum), "en" if english else "fr")
        reasons.append(f"Minimum average required: {value}/20." if english else f"Moyenne minimale demandée : {value}/20.")
    return status, reasons


def _check_section(rows: list[Any], section: str | None, english: bool) -> tuple[str, list[str]]:
    published = list(dict.fromkeys(name for row in rows for name in _PUBLISHED_SECTIONS.findall(row.description)))
    if not published:
        return "ok", ["Accessible after the preparatory cycle." if english
                      else "Accessible après le cycle préparatoire."]
    sections = _join(published, english)
    if not section:
        return "check", [f"Accepted preparatory sections: {sections}." if english
                         else f"Sections de prépa acceptées : {sections}."]
    if section in published:
        return "ok", [f"Your section ({section}) is accepted ({sections})." if english
                      else f"Votre section {section} fait partie de celles acceptées ({sections})."]
    return "no", [f"reserved for the {sections} sections" if english else f"réservée aux sections {sections}"]


def _check_speciality(rows: list[Any], speciality: str | None, level: str,
                      english: bool) -> tuple[str, list[str]]:
    best: tuple[str, list[str]] | None = None
    own = _content_words(speciality or "") | ({"ingenierie"} if level == "ingenieur" else set())
    for row in rows:
        quote = _quote(row.description)
        published = (f"published requirement: “{quote}”" if english else f"condition publiée : « {quote} »")
        text = tools._plain(row.description)
        content = _content_words(row.description)
        if "confirmer" in text or "precise" in text:
            reason = (f"Accepted specialties still to be confirmed with the school ({published})." if english
                      else f"Spécialités acceptées à confirmer auprès de l'école ({published}).")
            verdict = ("check", [reason])
        elif not content:
            verdict = ("ok", [published[0].upper() + published[1:] + "."])
        elif _words_match(own, content) or (level == "ingenieur" and "ingenierie" in text):
            verdict = ("ok", [f"Your specialty ({speciality}) matches the {published}." if english
                              else f"Votre spécialité ({speciality}) correspond à la {published}."])
        elif not speciality:
            verdict = ("check", [published[0].upper() + published[1:] + "."])
        else:
            verdict = ("check", [f"Your specialty ({speciality}) is not in the {published}: check with the school."
                                 if english else
                                 f"Votre spécialité ({speciality}) n'apparaît pas dans la {published} : "
                                 "à vérifier avec l'école."])
        if best is None or (verdict[0] == "ok" and best[0] != "ok"):
            best = verdict
    return best or ("check", [])


def _not_accessible(level: str, entries: set[str], english: bool) -> str:
    ordered = sorted(entries, key=LEVEL_RANK.get)
    if all(LEVEL_RANK[entry] < LEVEL_RANK[level] for entry in entries):
        return ("an earlier stage than your current level" if english
                else "formation qui commence plus tôt que votre niveau actuel")
    phrases = [ENTRY_LABELS[entry][1 if english else 0] for entry in ordered]
    return ("accessible after " if english else "accessible après ") + _join(phrases, english)


def _goal_quote(goal_words: set[str], offer: Offer) -> str | None:
    """Débouché publié le plus proche de l'objectif (« analyste financier » -> « Financial Analyst »)."""
    best, best_hits = None, 0
    for piece in re.split(r"\s*(?:[;,.:\n()/]|—|–| - )\s*", offer.career_outcomes):
        words = _content_words(piece)
        hits = sum(1 for word in goal_words if _words_match({word}, words))
        if hits > best_hits:
            best, best_hits = piece, hits
    return _quote(best)[:90] if best else None


def evaluate(offer: Offer, profile: dict[str, Any], prepa_ids: set, english: bool) -> Verdict:
    entries = _entries(offer, prepa_ids)
    levels = set(entries) or _FALLBACK_ENTRIES.get(offer.cycle, set())
    level = profile.get("level") or ""
    if not level:
        phrases = [ENTRY_LABELS[entry][1 if english else 0] for entry in sorted(levels, key=LEVEL_RANK.get)]
        reasons = ([("Accessible after " if english else "Accessible après ") + _join(phrases, english) + "."]
                   if phrases else [])
        return Verdict(offer, "check", reasons)
    entry = _entry_for(level, levels, offer.cycle)
    if entry is None:
        return Verdict(offer, "no", [_not_accessible(level, levels, english)] if levels else [])
    rows = entries.get(entry, [])
    if not rows:
        return Verdict(offer, "check", ["Admission requirements not published: check with the school." if english
                                        else "Conditions d'accès non publiées : à vérifier auprès de l'école."])
    if entry == "bac":
        status, reasons = _check_bac(rows, profile.get("series"), english)
    elif entry == "prepa":
        status, reasons = _check_section(rows, profile.get("section"), english)
    else:
        status, reasons = _check_speciality(rows, profile.get("speciality"), level, english)
    return Verdict(offer, status, reasons, used=[str(row.id) for row in rows if getattr(row, "id", None)])


def _notes(offer: Offer) -> list[str]:
    """Épreuve ou compétence demandée (entretien, niveau d'anglais…), à prévoir."""
    return [_quote(row.description) for row in offer.requirements
            if row.kind in {"entrance_exam", "skill"} and row.is_mandatory][:1]


@dataclass
class Assessment:
    recommended: list[Verdict]
    excluded: list[Verdict]
    accessible: list[Verdict]  # sans domaine ni objectif : formations ouvertes au profil


def assess(profile: dict[str, Any], offers: list[Offer], language: str,
           schools: list[str] | None = None) -> Assessment:
    english = language == "en"
    wanted = set(profile.get("domains") or [])
    goal_words = _content_words(profile.get("goals") or "") - _GOAL_STOP
    prepa_ids = {offer.id for offer in offers if offer.cycle == "preparatory"}
    scored, excluded, accessible = [], [], []
    for offer in offers:
        verdict = evaluate(offer, profile, prepa_ids, english)
        direct = wanted & offer.domains
        inherited = (wanted & offer.inherited) - direct
        verdict.goal_quote = _goal_quote(goal_words, offer)
        name_hit = bool(goal_words) and _words_match(goal_words, _content_words(offer.name))
        if verdict.status == "no":
            if direct or inherited:
                excluded.append(verdict)
            continue
        accessible.append(verdict)
        if not (direct or inherited or verdict.goal_quote or (not wanted and name_hit)):
            continue
        verdict.score = ((3 if direct else 2 if inherited else 0)
                         + (2 if verdict.status == "ok" else 0)
                         + (2 if verdict.goal_quote or name_hit else 0)
                         + (1 if schools and offer.school in schools else 0))
        scored.append((verdict, len(direct), len(offer.domains)))
    scored.sort(key=lambda item: (-item[0].score, -item[1], item[2], item[0].offer.name))
    excluded.sort(key=lambda verdict: verdict.offer.name)
    return Assessment([verdict for verdict, _, _ in scored[:MAX_RECOMMENDED]], excluded[:MAX_EXCLUDED], accessible)


# --------------------------------------------------------------------------- réponse

def _why_domain(verdict: Verdict, wanted: set[str], english: bool) -> str | None:
    offer = verdict.offer
    direct = sorted(wanted & offer.domains)
    if direct:
        return (f"Field: matches your interest in {_domain_names(direct, english)}." if english
                else f"Domaine : correspond à votre intérêt pour {_domain_names(direct, english)}.")
    related = [target.name for target in offer.leads_to if wanted & target.domains]
    if related:
        return (f"Field: leads to engineering cycles such as {_join(related[:2], english)}." if english
                else f"Domaine : prépare l'accès aux cycles ingénieurs, dont {_join(related[:2], english)}.")
    return None


def render(profile: dict[str, Any], assessment: Assessment, language: str) -> str:
    english = language == "en"
    wanted = set(profile.get("domains") or [])
    summary = ", ".join(_summary(profile, language))
    lines: list[str] = []
    if assessment.recommended:
        lines.append(("Here are the programs I recommend, based on your profile"
                      if english else "Voici les formations que je vous recommande, d'après votre profil")
                     + (f" ({summary})" if summary else "")
                     + (" and the published admission requirements:" if english
                        else " et les conditions d'admission publiées :"))
        for rank, verdict in enumerate(assessment.recommended, start=1):
            lines.append(f"\n{rank}. {verdict.offer.name} ({verdict.offer.school})")
            why = _why_domain(verdict, wanted, english)
            if why:
                lines.append(f"   - {why}")
            for reason in verdict.reasons:
                lines.append(f"   - Admission: {reason}" if english else f"   - Admission : {reason}")
            if verdict.goal_quote:
                lines.append(f"   - Goal: published career outcome “{verdict.goal_quote}”." if english
                             else f"   - Objectif : débouché publié « {verdict.goal_quote} ».")
            for note in _notes(verdict.offer):
                lines.append(f"   - To plan: {note}" if english else f"   - À prévoir : {note}")
    elif wanted or profile.get("goals"):
        lines.append(("None of our programs in this field matches your profile at the moment"
                      if english else "Aucune de nos formations de ce domaine ne correspond à votre profil pour l'instant")
                     + (f" ({summary})." if summary else "."))
    else:
        by_domain: dict[str, list[str]] = {}
        for verdict in assessment.accessible:
            label = next((d for d in sorted(verdict.offer.domains) if d != ENGINEERING), ENGINEERING)
            by_domain.setdefault(label, []).append(f"{verdict.offer.name} ({verdict.offer.school})")
        lines.append(("Programs open to your profile" if english else "Formations ouvertes à votre profil")
                     + (f" ({summary})" if summary else "") + (", by field:" if english else ", par domaine :"))
        for label in sorted(by_domain):
            lines.append(f"\n{_domain_names([label], english)}")
            lines += [f"- {name}" for name in by_domain[label]]
        lines.append("\nTell me which field interests you for a more precise recommendation (for example: "
                     "\"what do you recommend in computer science?\")." if english else
                     "\nDites-moi quel domaine vous attire pour une recommandation plus précise (par exemple : "
                     "« que me conseillez-vous en informatique ? »).")
    if assessment.excluded:
        lines.append("\nPrograms in this field that do not match your profile:" if english
                     else "\nFormations du domaine qui ne correspondent pas à votre profil :")
        lines += [f"- {verdict.offer.name} ({verdict.offer.school}) : {verdict.reasons[0]}"
                  if verdict.reasons else f"- {verdict.offer.name} ({verdict.offer.school})"
                  for verdict in assessment.excluded]
    lines.append("\nAdmission is decided by the school after reviewing your application. I can give you the "
                 "fees, curriculum or detailed requirements of any of these programs." if english else
                 "\nL'admission est décidée par l'école après étude de votre dossier. Je peux vous détailler "
                 "les frais, le programme ou les conditions de l'une de ces formations.")
    return "\n".join(lines)


# --------------------------------------------------------------------------- outil

def _from_candidate(conn: psycopg.Connection, candidate_id: str, profile: dict[str, Any]) -> None:
    """Profil du candidat connecté (espace candidat) : ce qui y figure n'est pas redemandé."""
    row = conn.execute("SELECT current_level, bac_series, interests, goals FROM candidate_profile "
                       "WHERE user_id = %s", (candidate_id,)).fetchone()
    if not row:
        return
    if "level" not in profile and row["current_level"]:
        level, _ = _parse_level(tools._plain(row["current_level"]), True)
        if level:
            profile["level"] = level
    if "series" not in profile and row["bac_series"]:
        series, _ = _parse_series(tools._plain(row["bac_series"]), True)
        if series:
            profile["series"] = series
    interests = row["interests"] if isinstance(row["interests"], list) else []
    if "domains" not in profile and interests:
        domains = parse_domains(tools._plain(" ".join(str(item) for item in interests)))
        if domains:
            profile["domains"] = domains
    if "goals" not in profile and row["goals"]:
        profile["goals"] = _clean(row["goals"], 150)


def _save_state(conn: psycopg.Connection, context: ToolContext, profile: dict[str, Any], active: bool) -> None:
    if not context.conversation_id:
        return
    if active:
        tools._save_workflow(conn, context, tools.ORIENTATION_ACTIVE, tools.ORIENTATION_STATE, profile)
        return
    # Fini : le parcours n'est plus actif, mais le profil reste (une nouvelle demande le réutilise).
    conn.execute(
        "UPDATE conversation SET profile_draft = jsonb_set(coalesce(profile_draft, '{}'::jsonb) - %s, "
        "%s, %s::jsonb, true) WHERE id = %s",
        (tools.ORIENTATION_ACTIVE, [tools.ORIENTATION_STATE], Jsonb(profile), context.conversation_id),
    )


def _save_recommendations(conn: psycopg.Connection, candidate_id: str, verdicts: list[Verdict]) -> None:
    """Recommandations proposées au candidat connecté, pour l'équipe de l'école (statut « proposed »)."""
    try:
        with conn.transaction():
            conn.execute("UPDATE recommendation SET status = 'superseded' WHERE candidate_id = %s "
                         "AND origin = 'ai' AND status = 'proposed'", (candidate_id,))
            for rank, verdict in enumerate(verdicts, start=1):
                why = list(verdict.reasons)
                if verdict.goal_quote:
                    why.append(f"« {verdict.goal_quote} »")
                conn.execute(
                    "INSERT INTO recommendation (candidate_id, program_id, rank, score, justification, sources, "
                    "origin, status) VALUES (%s, %s, %s, %s, %s, %s, 'ai', 'proposed') "
                    "ON CONFLICT (candidate_id, program_id) WHERE status IN ('proposed', 'confirmed') DO NOTHING",
                    (candidate_id, verdict.offer.id, rank, min(100, round(verdict.score * 100 / 8)),
                     " ".join(why) or verdict.offer.name,
                     Jsonb([{"type": "program", "code": verdict.offer.code}]
                           + [{"type": "admission_requirement", "id": item} for item in verdict.used])),
                )
    except psycopg.Error:
        logger.warning("Recommandations non enregistrées pour le candidat %s.", candidate_id, exc_info=True)


def recommend(conn: psycopg.Connection, _arguments: dict, context: ToolContext) -> ToolResult:
    english = context.language == "en"
    active = bool(context.workflow_state.get(tools.ORIENTATION_ACTIVE))
    saved = tools._state(context, tools.ORIENTATION_STATE)
    profile = {key: saved[key] for key in PROFILE_KEYS if key in saved}
    awaiting = saved.get("awaiting") if active else None
    attempts = dict(saved.get("attempts") or {}) if active else {}
    if not active and context.actor_role == "candidate" and context.candidate_id:
        _from_candidate(conn, context.candidate_id, profile)

    updates = read_answer(context.message, awaiting, profile)
    misunderstood = False
    if awaiting and awaiting not in updates:
        if awaiting != "level" and is_skip(context.message):
            updates[awaiting] = EMPTY[awaiting]
        else:
            attempts[awaiting] = attempts.get(awaiting, 0) + 1
            if attempts[awaiting] >= MAX_ATTEMPTS:
                updates[awaiting] = EMPTY[awaiting]
            else:
                misunderstood = True
    profile.update(updates)

    missing = next_missing(profile)
    if missing:
        state = {**profile, "awaiting": missing, "attempts": attempts, "language": context.language}
        _save_state(conn, context, state, active=True)
        parts = []
        if not active:
            parts.append("I will suggest programs that fit your profile, based on the published admission "
                         "requirements. I need a few details first." if english else
                         "Je vais vous proposer des formations adaptées à votre profil, d'après les conditions "
                         "d'admission publiées. J'ai besoin de quelques informations.")
        recorded = {key: value for key, value in updates.items() if value}
        if recorded.keys() & {"series", "section", "speciality"} and "level" not in recorded:
            recorded["level"] = profile.get("level")  # « bac Mathématiques » plutôt que « section … »
        noted = _summary(recorded, context.language)
        if noted:
            parts.append(("Noted: " if english else "C'est noté : ") + ", ".join(noted) + ".")
        if misunderstood:
            parts.append("I did not understand your answer." if english else "Je n'ai pas bien compris votre réponse.")
        parts.append(question(missing, profile, context.language))
        reply = "\n\n".join(parts)
        return ToolResult(TOOL_NAME, "workflow", reply, "ask_question", reply=reply)

    offers = load_offers(conn)
    codes = {offer.school for offer in offers}
    plain = tools._plain(context.message)
    schools = sorted(code for code in codes if re.search(rf"\b{re.escape(code.casefold())}\b", plain))
    assessment = assess(profile, offers, context.language, schools)
    reply = render(profile, assessment, context.language)
    _save_state(conn, context, {**profile, "awaiting": None, "language": context.language}, active=False)
    if context.actor_role == "candidate" and context.candidate_id and assessment.recommended:
        _save_recommendations(conn, context.candidate_id, assessment.recommended)
    return ToolResult(TOOL_NAME, "workflow", reply, "explain_program", reply=reply)
