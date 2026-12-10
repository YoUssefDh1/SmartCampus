"""Identification du besoin du candidat et choix de l'outil (SA-62).

1. Règles d'abord (sans LLM, donc rapides et testables) : mots-clés en français,
   anglais, tunisien et arabizi pour reconnaître le besoin, puis les noms des
   formations du catalogue pour savoir de quelle formation il parle.
2. Si les règles ne reconnaissent rien, le LLM peut choisir l'outil : il répond en
   JSON, et ce JSON est vérifié (outil connu, code de formation existant) avant
   toute exécution.
"""
from __future__ import annotations

import json
import logging
import re
import unicodedata
from dataclasses import dataclass

from app.agents import glossary
from app.agents.profile import extract_profile_signals
from app.agents.tools import PROGRAM_TOOLS, TOOLS, CatalogProgram, ToolCall
from app.core.config import Settings
from app.core.errors import AIUnavailableError
from app.services import llm_service

logger = logging.getLogger(__name__)

NEED_HANDOVER = "handover"
NEED_COMPARE = "compare"
NEED_FEES = "fees"
NEED_ADMISSION = "admission"
NEED_CURRICULUM = "curriculum"
NEED_PREREGISTRATION = "preregistration"
NEED_APPOINTMENT = "appointment"
NEED_DETAILS = "details"
NEED_SEARCH = "search"
NEED_RECOMMEND = "recommend"
ORIENTATION_TOOL = "recommander_formations"

# Ordre = priorité : « frais d'inscription » est une question de frais, pas une inscription.
NEED_RULES: tuple[tuple[str, re.Pattern], ...] = tuple((need, re.compile(pattern)) for need, pattern in (
    (NEED_HANDOVER,
     # « un conseiller » est une personne ; « pouvez-vous me conseiller ? » demande un conseil.
     r"\b(?:(?<!me )(?<!m )(?<!te )(?<!vous )(?<!nous )conseill(?:er|ere)s?|humain|personne reelle|vraie personne|"
     r"parler (?:a|avec) (?:quelqu un|une personne|un responsable|un conseiller|l administration)|"
     r"reclamation|plainte|advisor|human|real person|talk to (?:someone|a person)|"
     r"speak (?:to|with) (?:someone|a person)|nahki m3a|nehki m3a|n7eb nahki|nheb nahki|"
     r"مستشار|نحكي مع|انسان)\b"),
    (NEED_COMPARE,
     r"\b(?:compar\w*|differences?|versus|vs|lequel choisir|laquelle choisir|which is better|"
     r"farq|الفرق|نقارن)\b"),
    # Orientation : le candidat demande quoi choisir (outil recommander_formations).
    (NEED_RECOMMEND,
     r"\b(?:(?:que|quoi|qu est ce que) (?:vous )?(?:me )?(?:conseill\w*|recommand\w*)|"
     r"(?:me|m) (?:conseill\w*|recommand\w*|orient\w*)|(?:conseill|recommand)\w* moi|oriente[rz]? moi|"
     r"aide[rz]? moi a choisir|(?<!lettre de )(?<!lettres de )recommandations?|orientation|"
     r"quel(?:le)?s? (?:formations?|filieres?|licences?|masters?|etudes?|parcours|specialites?) "
     r"(?:choisir|faire|pour moi|me (?:convien\w*|conseill\w*|recommand\w*))|"
     r"que choisir|quoi choisir|quoi etudier|que faire apres|quoi faire apres|"
     r"sais pas quoi (?:faire|etudier|choisir)|what should i study|"
     r"what (?:program|course|degree)s? should i|which (?:program|course|degree)s? (?:should i|suits? me|"
     r"is right for me)|(?<!letter of )(?<!letters of )recommend\w*|advise me|"
     r"chnowa na9ra|chnoua na9ra|chnowa nakra|chnoua nakra|wajahni|wajjahni)\b"),
    (NEED_FEES,
     r"\b(?:frais|prix|cout\w*|tarifs?|payer|paiements?|mensualites?|tranches?|fees?|costs?|"
     r"prices?|tuition|how much|b?9add?[ae]c?h|b?qadd?[ae]c?h|b?kadd?[ae]c?h|chhal|flous|"
     r"yet?kall?ef\w*|tkall?ef\w*|"
     r"قداش|بقداش|معاليم|فلوس|الثمن)\b"),
    (NEED_ADMISSION,
     r"\b(?:admission\w*|admis|admissible|conditions?|prerequis|pre requis|criteres?|acces|"
     r"eligib\w*|requirements?|chourout|chrout|nod5ol|nodkhol|nedkhol|شروط|القبول|ندخل)\b"),
    (NEED_CURRICULUM,
     r"\b(?:matieres?|modules?|cours|curriculum|plan d etudes?|programme d etudes?|"
     r"programme des cours|programme pedagogique|subjects?|courses?|ects|credits?|semestres?|"
     r"na9raw|nakraw|المواد|نقراو)\b"),
    (NEED_APPOINTMENT,
     r"\b(?:rendez vous|entretien|appointment|interview|meeting|prendre un rdv|rdv|"
     r"موعد|مقابلة)\b"),
    (NEED_PREREGISTRATION,
     r"\b(?:pre ?inscri\w*|inscri\w*|candidater|candidature|postuler|register|registration|"
     r"apply|enrol\w*|nsajel|nsajjel|نسجل|التسجيل)\b"),
    (NEED_DETAILS,
     r"\b(?:debouches?|metiers?|carrieres?|emplois?|duree|combien d annees|"
     r"langues? d enseignement|specialites?|parcours|career\w*|jobs?|tell me about|"
     r"nekhdem|nakhdem|khedma|نخدم|خدمة)\b"),
    (NEED_SEARCH,
     r"\b(?:formations?|filieres?|etudier|programs?|"
     r"degrees?|study|na9ra|nakra|نقرا|اختصاص\w*)\b"),
))

TOOL_FOR_NEED = {
    NEED_FEES: "frais_scolarite",
    NEED_ADMISSION: "conditions_admission",
    NEED_CURRICULUM: "programme_etudes",
    NEED_DETAILS: "fiche_formation",
}
NEEDS_PROGRAM = {NEED_FEES, NEED_ADMISSION, NEED_CURRICULUM, NEED_DETAILS, NEED_PREREGISTRATION, NEED_COMPARE}

# Mots trop courants dans les noms de formations pour en désigner une seule.
STOP_WORDS = {"en", "de", "des", "du", "la", "le", "les", "l", "d", "et", "a", "au", "aux", "the", "in", "of"}
GENERIC_WORDS = {"cycle", "licence", "license", "master", "mastere", "ingenieur", "genie", "sciences",
                 "science", "professionnel", "professionnelle", "national", "nationale", "integre",
                 "integree", "diplome", "bachelor", "formation"}
ALIASES = {"info": "informatique", "informatiques": "informatique", "prepa": "preparatoire",
           "preparatoires": "preparatoire", "management": "gestion", "finances": "finance",
           "mastere": "master", "masters": "master", "license": "licence",
           # « Diplôme National d'Architecte » : on parle plutôt d'« architecture ».
           "architecture": "architecte", "architectes": "architecte",
           "architectural": "architecte", "architecturale": "architecte"}
INTEREST_QUERIES = {"Informatique": "informatique", "Gestion": "gestion",
                    "Génie Civil": "civil", "Génie Industriel": "industriel",
                    "Santé": "infirmières", "Architecture": "architecture"}

GREETING = re.compile(r"\b(?:bonjour|bonsoir|salut|merci|hello|hi|thanks|thank you|aslema|ahla|"
                      r"ya3tik saha|y3aychek|عسلامة|السلام|شكرا|يعطيك الصحة)\b")
HISTORY_USER_MESSAGES = 3
SELECTION_MAX_TOKENS = 80
# Jamais choisis par le LLM : ces parcours ne démarrent que sur une demande claire (règles).
WORKFLOW_ONLY_TOOLS = {
    "preparer_preinscription", "soumettre_preinscription", "lister_creneaux",
    "preparer_rendezvous", "reserver_rendezvous", ORIENTATION_TOOL,
}
# Pendant l'orientation, ces questions sont d'autres sujets (réponse normale, puis rappel).
LEAVES_ORIENTATION = {NEED_FEES, NEED_ADMISSION, NEED_CURRICULUM, NEED_COMPARE, NEED_HANDOVER,
                      NEED_APPOINTMENT, NEED_PREREGISTRATION}

CLARIFY_HINT = (
    "\nThe student asked about a specific program detail without naming the program. If the "
    "excerpts and the conversation do not make clear which program is meant, ask the student "
    "which program and school they mean."
)
PREREGISTRATION_HINT = (
    "\nThe student asks how to apply or pre-register, and is not logged in. Never claim that an "
    "application was submitted. Answer briefly from the official information only; the system "
    "adds a sentence telling them to log in with a candidate account. Do not invent dates, "
    "documents, steps or deadlines."
)

SELECTION_PROMPT = """\
You are the tool selector of SmartCampus, a university orientation assistant.
Choose the ONE tool that best helps answer the student's latest message, or "none".
The student may write in French, English, Tunisian Arabic or Arabizi.

Tools:
@@TOOLS@@

Programs in the official catalog (code: name, school):
@@PROGRAMS@@

Rules:
- Use a program code only if the student clearly refers to that program.
- Greetings, thanks, small talk and questions these tools cannot answer: "none".
- Answer with ONE line of JSON and nothing else, for example:
{"tool": "frais_scolarite", "program_code": "ING-INFO"}
{"tool": "rechercher_formations", "query": "informatique", "school": null}
{"tool": "none"}
"""


@dataclass
class Decision:
    need: str | None = None
    call: ToolCall | None = None
    next_action: str | None = None  # imposé par le besoin ; sinon celui de l'outil
    hint: str = ""
    login_required: bool = False    # SA-76 : visiteur qui demande une démarche réservée aux candidats


# --------------------------------------------------------------------------- texte

def normalize(text: str) -> str:
    """Minuscules, sans accents ni apostrophes : « Génie l'IIT » -> « genie l iit »."""
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[’'`´\-_/]", " ", text)


def _words(text: str) -> set[str]:
    return {ALIASES.get(word, word) for word in re.findall(r"\w+", normalize(text))}


def distinctive_words(text: str) -> set[str]:
    """Mots qui désignent une formation précise (« big », « data », « cybersecurite »), sans les
    mots courants (« licence », « génie », « de »…)."""
    return _words(text) - STOP_WORDS - GENERIC_WORDS


def detect_need(text: str | None) -> str | None:
    if not text:
        return None
    normalized = normalize(text)
    for need, pattern in NEED_RULES:
        if pattern.search(normalized):
            return need
    return None


# « Quelles formations propose l'ISB ? », « What programs do you offer? » : une simple demande de
# liste, à laquelle le Backend répond lui-même (noms officiels exacts, liste complète).
_PROGRAM_WORDS = r"(?:formations?|filieres?|programmes?|programs?|licences?|masters?|cycles?|cursus|degrees?|courses?)"
# Tunisien en écriture arabe : « التكوينات », « الاختصاصات », « الشعب ».
_ARABIC_PROGRAM_WORDS = r"(?:\w*تكوين\w*|\w*اختصاص\w*|\w*شعب\w*)"
_ARABIZI_WHAT = r"(?:a?chno(?:u|w|uw)?a|a?chn(?:i|e)y?a|a?chnya|ech)"
_ARABIZI_YOU_HAVE = r"(?:3andkom|3andkoum|3andkm|andkom|3andek|3andik)"
LIST_REQUEST = re.compile(
    rf"\b(?:quel(?:le)?s? (?:sont (?:les|vos) )?{_PROGRAM_WORDS}|"
    rf"(?:liste[rz]?|list|show|donne[rz]? moi|affiche[rz]?|montre[rz]? moi)\b.*\b{_PROGRAM_WORDS}|"
    rf"{_PROGRAM_WORDS} (?:propos\w*|offert\w*|disponibles?|available|offered|existants?)|"
    rf"(?:propos\w*|offr\w*|offer\w*|avez vous|vous avez|y a t il|il y a|do you have|is there|"
    rf"are there)\b.*\b{_PROGRAM_WORDS}|"
    rf"(?:what|which) {_PROGRAM_WORDS}|"
    # Arabizi : « chnowa les formations eli 3andkom fi ISB ? », « 3andkom formation fi … ? »
    rf"(?:{_ARABIZI_WHAT}|{_ARABIZI_YOU_HAVE})\b.*\b{_PROGRAM_WORDS}|"
    rf"{_PROGRAM_WORDS}\b.*\b{_ARABIZI_YOU_HAVE}|"
    # Écriture arabe : « شنوة التكوينات اللي عندكم ؟ », « عندكم اختصاص في … ؟ »
    rf"(?:\w*شنو\w*|\w*شني\w*|ماهي|ما هي|\w*عندكم)\b.*{_ARABIC_PROGRAM_WORDS}|"
    rf"{_ARABIC_PROGRAM_WORDS}.*\b\w*عندكم)\b"
)


# Mots d'une demande de liste générale (« quelles formations proposez-vous ? ») : s'il reste un
# autre mot (« … en astronomie ? »), la liste complète ne répond pas à la question.
_LIST_FILLER = {
    "quel", "quelle", "quelles", "quels", "sont", "vos", "les", "des", "est", "que", "qu", "il", "y", "a", "t",
    "vous", "nous", "avez", "proposez", "propose", "proposes", "proposee", "proposees", "offrez", "offre",
    "offert", "offertes", "disponible", "disponibles", "existe", "existent", "existantes", "liste", "lister",
    "listez", "donnez", "donne", "moi", "montrez", "montre", "affichez", "affiche", "toutes", "tous", "votre",
    "chez", "ecole", "etablissement", "institut", "what", "which", "do", "does", "you", "your", "offer",
    "offered", "available", "have", "there", "are", "is", "the", "list", "show", "me", "all", "school",
    "of", "at", "in", "en", "de", "du", "la", "le", "l", "d", "au", "aux", "ce", "se", "on", "peut", "on",
    "bonjour", "salut", "hello", "hi", "svp", "please", "merci", "actuellement", "cette", "annee",
    "un", "une", "an", "any", "some",
    # Arabizi
    "chnowa", "chnoua", "chnouwa", "chnowwa", "achnowa", "chnia", "chniya", "chneya", "chnya", "ech",
    "eli", "elli", "illi", "li", "3andkom", "3andkoum", "3andkm", "andkom", "3andek", "3andik", "fi", "f",
    "fel", "fil", "mta3", "mte3", "mta3kom", "el", "w", "ya", "salam", "aslema", "3aslema", "sahbi",
    # Écriture arabe
    "شنوة", "شنوا", "شنوه", "اشنوة", "شنية", "شنيا", "شنيه", "ماهي", "ما", "هي", "اللي", "الي", "عندكم",
    "في", "متاع", "متاعكم", "السلام", "عسلامة",
}
_ARABIC_PROGRAM_WORD = re.compile(_ARABIC_PROGRAM_WORDS)
# « une formation en médecine », « formation fi astronomie », « an astronomy program » : le sujet
# demandé. S'il n'est pas dans le catalogue, la recherche le dit (« aucune formation ne correspond »).
_TOPIC = re.compile(rf"\b{_PROGRAM_WORDS} (?:en|in|de|d|fi|f|of|on|about) (\w+)|\b(?:an?|any|some) (\w+) {_PROGRAM_WORDS}\b")
# Après « formation en … » : une langue ou une modalité, pas un domaine.
_NOT_A_TOPIC = {"ligne", "alternance", "continue", "presentiel", "distanciel", "soir", "cours", "anglais",
                "francais", "arabe", "english", "french", "arabic", "online", "other", "autres", "new",
                "nouvelles", "good", "best", "tunisie", "tunisia"}


def asks_for_list(message: str) -> bool:
    return LIST_REQUEST.search(normalize(message)) is not None


def _program_words() -> set[str]:
    words = set(re.findall(r"\w+", _PROGRAM_WORDS))  # « formations », « licences »…
    return words | {word[:-1] for word in words if word.endswith("s")}


def _topic_words(message: str, catalog: list[CatalogProgram]) -> list[str]:
    """Mots du message qui ne servent pas à demander une liste ni à nommer une école."""
    schools = {program.school.casefold() for program in catalog}
    skipped = _LIST_FILLER | _program_words() | schools
    return [word for word in re.findall(r"\w+", normalize(message))
            if word not in skipped and not _ARABIC_PROGRAM_WORD.fullmatch(word)]


def unlisted_topic(message: str, catalog: list[CatalogProgram]) -> str | None:
    """Le domaine demandé dans une demande de liste (« … en médecine »), tel que l'étudiant l'a
    écrit, si ce n'est ni un mot de liste, ni une école, ni un mot générique."""
    excluded = (_LIST_FILLER | _program_words() | {p.school.casefold() for p in catalog}
                | GENERIC_WORDS | STOP_WORDS | _NOT_A_TOPIC)
    for match in _TOPIC.finditer(normalize(message)):
        word = match.group(1) or match.group(2)
        if len(word) > 2 and not word.isdigit() and word not in excluded:
            return next((original for original in re.findall(r"\w+", message) if normalize(original) == word),
                        word)
    return None


def answered_by_list(message: str, arguments: dict, catalog: list[CatalogProgram]) -> bool:
    """La liste écrite par le Backend répond-elle entièrement au message ? Oui si la recherche porte
    sur le sujet demandé (trouvé ou non dans le catalogue), ou si le message ne demande que la
    liste générale. « L'IIT propose-t-il une formation en médecine ? » : l'école seule ne suffit
    pas, la liste des formations de l'IIT ne répond pas à la question."""
    if not asks_for_list(message):
        return False
    if arguments.get("query"):
        return True
    return not _topic_words(message, catalog)


def continues_orientation(message: str, message_need: str | None) -> bool:
    """Réponse à une question de l'orientation (« bac math », « informatique », « je ne sais
    pas »), ou autre question posée au milieu (« quels sont les frais ? »)."""
    if message_need == NEED_RECOMMEND:
        return True
    if message_need in LEAVES_ORIENTATION:
        return False
    from app.agents.tools import _looks_like_a_question

    return not _looks_like_a_question(message)


def worth_asking_llm(message: str) -> bool:
    """Pas d'appel LLM pour une salutation ou un message de deux mots."""
    words = re.findall(r"\w+", message)
    if len(words) < 3:
        return False
    return not (GREETING.search(normalize(message)) and len(words) <= 5)


# --------------------------------------------------------------------------- formations

def mentioned_schools(text: str, catalog: list[CatalogProgram]) -> list[str]:
    """Écoles citées par leur code (« IIT ») ou leur nom (« institut international de technologie »)."""
    words = _words(text)
    padded = f" {' '.join(re.findall(r'\w+', normalize(text)))} "
    return sorted({
        p.school for p in catalog
        if p.school.casefold() in words
        or (p.institution_name and f" {' '.join(re.findall(r'\w+', normalize(p.institution_name)))} " in padded)
    })


def scored_matches(texts: list[str | None], catalog: list[CatalogProgram]) -> list[tuple[int, CatalogProgram]]:
    """Formations du catalogue citées dans le texte, de la plus probable à la moins probable."""
    joined = " ".join(text for text in texts if text)
    if not joined.strip():
        return []
    words = _words(joined)
    normalized = normalize(joined)
    schools = set(school.casefold() for school in mentioned_schools(joined, catalog))
    scored = []
    for program in catalog:
        if schools and program.school.casefold() not in schools:
            continue  # l'étudiant parle d'une autre école
        name_words = _words(program.name) - STOP_WORDS
        strong_hits = (name_words - GENERIC_WORDS) & words
        code_hit = re.search(rf"\b{re.escape(normalize(program.code))}\b", normalized) is not None
        if not strong_hits and not code_hit:
            continue
        score = 2 * len(strong_hits) + len(name_words & GENERIC_WORDS & words) + (5 if code_hit else 0)
        scored.append((score, program))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored


def match_programs(texts: list[str | None], catalog: list[CatalogProgram]) -> list[CatalogProgram]:
    return [program for _, program in scored_matches(texts, catalog)]


def _history_matches(message: str, history: list[dict],
                     catalog: list[CatalogProgram]) -> list[tuple[int, CatalogProgram]]:
    """Question de suivi (« et les frais ? ») : la formation est dans les messages précédents."""
    previous = list(history)
    if previous and previous[-1].get("role") == "user" and previous[-1].get("content") == message:
        previous = previous[:-1]
    user_messages = [row for row in reversed(previous) if row.get("role") == "user"][:HISTORY_USER_MESSAGES]
    for row in user_messages:
        found = scored_matches([str(row.get("content", ""))], catalog)
        if found:
            return found
    last_assistant = next((row for row in reversed(previous) if row.get("role") == "assistant"), None)
    if last_assistant:
        found = scored_matches([str(last_assistant.get("content", ""))], catalog)
        if len(found) == 1:
            return found
    return []


def _search_arguments(texts: list[str | None], catalog: list[CatalogProgram]) -> dict:
    joined = " ".join(text for text in texts if text)
    # D'abord un mot du message qui figure dans le nom d'une formation (« marketing », « droit »…),
    # sinon le centre d'intérêt détecté (« informatique », « gestion »…).
    catalog_words = set().union(*(_words(p.name) for p in catalog)) - STOP_WORDS - GENERIC_WORDS if catalog else set()
    hits = [w for w in re.findall(r"\w+", normalize(joined)) if len(w) > 3 and ALIASES.get(w, w) in catalog_words]
    interests = extract_profile_signals(joined)["interests"]
    query = hits[0] if hits else next((INTEREST_QUERIES[i] for i in interests if i in INTEREST_QUERIES), None)
    schools = mentioned_schools(joined, catalog)
    return {"query": query, "school": schools[0] if len(schools) == 1 else None}


def _only_program_of_school(texts: list[str | None], catalog: list[CatalogProgram]) -> list[CatalogProgram]:
    """« Les frais à l'ISA ? » : une école qui n'a qu'une formation désigne cette formation."""
    schools = mentioned_schools(" ".join(text for text in texts if text), catalog)
    if len(schools) != 1:
        return []
    programs = [program for program in catalog if program.school == schools[0]]
    return programs if len(programs) == 1 else []


# --------------------------------------------------------------------------- décision par règles

def decide(message: str, search_query: str | None, history: list[dict],
           catalog: list[CatalogProgram], actor_role: str = "guest",
           workflow_state: dict | None = None) -> Decision:
    # Le glossaire ajoute le sens français des mots tunisiens (« الإعلامية » -> informatique) :
    # la formation est reconnue même quand la reformulation du LLM la traduit mal.
    glossed = glossary.gloss(message)
    texts = [message, glossed, search_query]
    need = detect_need(message) or detect_need(glossed) or detect_need(search_query)
    state = workflow_state or {}
    # Pendant un parcours, seul le message lui-même peut changer de sujet : la reformulation
    # du LLM (« conditions d'admission du cycle préparatoire ») ne doit pas faire sortir de la
    # préinscription un candidat qui répond simplement « Cycle préparatoire à l'IIT ».
    message_need = detect_need(message)
    if state.get("orientation_workflow_active") and continues_orientation(message, message_need):
        return Decision(NEED_RECOMMEND, ToolCall(ORIENTATION_TOOL))
    if (actor_role == "candidate" and state.get("appointment_workflow_active")
            and message_need in {None, NEED_APPOINTMENT}):
        return Decision(NEED_APPOINTMENT, ToolCall("preparer_rendezvous"))
    if actor_role == "candidate" and state.get("preregistration_workflow_active"):
        if message_need not in {NEED_FEES, NEED_ADMISSION, NEED_CURRICULUM, NEED_DETAILS,
                                NEED_COMPARE, NEED_HANDOVER, NEED_APPOINTMENT, NEED_RECOMMEND}:
            return Decision(NEED_PREREGISTRATION, ToolCall("preparer_preinscription"))
    if message_need == NEED_RECOMMEND:
        # Visiteur ou candidat : l'orientation ne demande pas de compte.
        return Decision(NEED_RECOMMEND, ToolCall(ORIENTATION_TOOL))
    if need == NEED_RECOMMEND:
        need = NEED_SEARCH  # seule la reformulation parle d'orientation : simple recherche
    matches = scored_matches(texts, catalog)
    if need in NEEDS_PROGRAM and not matches:
        matches = _history_matches(message, history, catalog)
    programs = [program for _, program in matches]
    # Plusieurs formations à égalité : la question les concerne toutes.
    tied = [program for score, program in matches if matches and score == matches[0][0]]

    if need == NEED_HANDOVER:
        return Decision(need, ToolCall("relais_humain"))

    if need == NEED_APPOINTMENT and actor_role == "candidate":
        return Decision(need, ToolCall("lister_creneaux"), next_action="start_preregistration")
    if need == NEED_APPOINTMENT:
        return Decision(need, None, next_action="start_preregistration", login_required=True)

    if need == NEED_COMPARE or (need in TOOL_FOR_NEED and len(tied) > 1):
        candidates = programs if need == NEED_COMPARE else tied
        if len(candidates) >= 2:
            ids = [str(p.id) for p in candidates[:3]]
            return Decision(need, ToolCall("comparer_formations", {"program_ids": ids}))
        if candidates:
            return Decision(need, ToolCall("fiche_formation", {"program_id": str(candidates[0].id)}))
        return Decision(need, ToolCall("rechercher_formations", _search_arguments(texts, catalog)))

    if need in TOOL_FOR_NEED:
        if not programs:
            programs = _only_program_of_school(texts, catalog)
        if programs:
            return Decision(need, ToolCall(TOOL_FOR_NEED[need], {"program_id": str(programs[0].id)}))
        return Decision(need, None, next_action="ask_question", hint=CLARIFY_HINT)

    if need == NEED_PREREGISTRATION:
        if actor_role == "candidate":
            return Decision(need, ToolCall("preparer_preinscription"),
                            next_action="start_preregistration")
        call = (ToolCall("conditions_admission", {"program_id": str(programs[0].id)})
                if programs else None)
        return Decision(need, call, next_action="start_preregistration", hint=PREREGISTRATION_HINT,
                        login_required=True)

    if need == NEED_SEARCH:
        arguments = _search_arguments(texts, catalog)
        if not arguments["query"] and asks_for_list(message):
            arguments["query"] = unlisted_topic(message, catalog)
        return Decision(need, ToolCall("rechercher_formations", arguments))

    if programs:
        # Aucun besoin précis, mais une formation est citée : on donne sa fiche.
        return Decision(None, ToolCall("fiche_formation", {"program_id": str(programs[0].id)}))
    return Decision()


# --------------------------------------------------------------------------- choix par le LLM

def parse_selection(raw: str, catalog: list[CatalogProgram]) -> ToolCall | None:
    """Vérifie le JSON du LLM : outil connu, codes de formation existants. Sinon, aucun outil."""
    match = re.search(r"\{.*?\}", raw or "", re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    name = str(data.get("tool") or "none").strip()
    if name not in TOOLS or name in WORKFLOW_ONLY_TOOLS:
        return None
    by_code = {program.code.casefold(): program for program in catalog}

    if name in PROGRAM_TOOLS:
        program = by_code.get(str(data.get("program_code") or "").strip().casefold())
        return ToolCall(name, {"program_id": str(program.id)}, "llm") if program else None
    if name == "comparer_formations":
        codes = data.get("program_codes")
        if not isinstance(codes, list):
            return None
        programs = list(dict.fromkeys(by_code[c.strip().casefold()] for c in codes
                                      if isinstance(c, str) and c.strip().casefold() in by_code))
        if len(programs) < 2:
            return None
        return ToolCall(name, {"program_ids": [str(p.id) for p in programs[:3]]}, "llm")
    if name == "rechercher_formations":
        query = data.get("query")
        school = data.get("school")
        schools = {program.school.casefold(): program.school for program in catalog}
        query = query.strip()[:100] if isinstance(query, str) and query.strip() else None
        school = schools.get(school.strip().casefold()) if isinstance(school, str) else None
        if query and query.casefold() in schools:
            # Le modèle met parfois le nom de l'école comme mot-clé (« IIT ») : c'est un filtre
            # d'école, pas un sujet de formation.
            school, query = school or schools[query.casefold()], None
        return ToolCall(name, {"query": query, "school": school}, "llm")
    return ToolCall(name, {}, "llm")


async def select_with_llm(message: str, catalog: list[CatalogProgram], *,
                          settings: Settings, excluded: frozenset[str] = frozenset()) -> ToolCall | None:
    """`excluded` : outils désactivés par la configuration de l'agent, jamais proposés au modèle."""
    tools_text = "\n".join(
        f"- {tool.name} : {tool.description} Format : {tool.arguments}"
        for tool in TOOLS.values() if tool.name not in WORKFLOW_ONLY_TOOLS and tool.name not in excluded
    )
    programs_text = "\n".join(f"- {p.code} : {p.name} ({p.school})" for p in catalog) or "(aucune)"
    prompt = SELECTION_PROMPT.replace("@@TOOLS@@", tools_text).replace("@@PROGRAMS@@", programs_text)
    messages = [{"role": "system", "content": prompt}, {"role": "user", "content": message}]
    try:
        raw = await llm_service.generate_reply(
            messages, settings=settings, temperature=0, max_tokens=SELECTION_MAX_TOKENS
        )
    except AIUnavailableError:
        logger.warning("Choix d'outil par le LLM impossible : on continue sans outil.")
        return None
    call = parse_selection(raw, catalog)
    return None if call is not None and call.name in excluded else call
