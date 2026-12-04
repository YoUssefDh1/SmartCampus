import re
from dataclasses import dataclass

ARABIC_SCRIPT = re.compile(r"[\u0600-\u06ff]")
TOKENS = re.compile(r"[\w']+", re.UNICODE)

# Arabizi : chiffres utilisés comme lettres arabes (3=ع, 5=خ, 7=ح, 9=ق) collés à des
# lettres latines, ex. « ma3andich », « n7eb », « 9adech ». Exclut « m2 », « l3 », « s5 ».
ARABIZI_DIGIT_WORD = re.compile(r"\b(?=\w*[a-z][3579]|\w*[3579][a-z])[a-z3579']{3,}\b")

TUNISIAN_MARKERS = {
    # questions
    "chneya", "chnia", "chniya", "chnoua", "chnowa", "chnouwa", "chnouma",
    "chkoun", "kifech", "kifeh", "kifach", "3lech", "alech", "win", "wa9tech",
    "waktech", "9adech", "9adeh", "kadech", "kadeh", "9addech", "ech", "wesh",
    # verbes et expressions courantes
    "nheb", "n7eb", "n7ib", "nhib", "najm", "najem", "najjem", "nejjem",
    "tnajjem", "tnajem", "lezem", "lazem", "bech", "besh", "bch", "na9ra",
    "nakra", "nekra", "nod5ol", "nodkhol", "nwali", "nkammel", "nkamel",
    "tansahni", "tnsahni", "chouf", "ya3tik", "yaatik", "saha", "aslema",
    "3aslema", "barcha", "barsha", "chwaya", "chwaye", "behi", "yesser",
    "famma", "fama", "ma3andich", "3andi", "andi", "mta3", "mte3", "mtaa",
    "mte3i", "mta3i", "ta3", "taa", "fel", "lel", "ama", "ena",
    "enti", "inti", "houma", "flous", "9raya", "kraya", "5edma", "khedma",
}
FRENCH_MARKERS = {
    "admission", "bac", "bonjour", "combien", "comment", "conditions", "conseiller",
    "école", "etudes", "études", "formation", "formations", "frais",
    "informatique", "je", "j'aime", "les", "meilleures", "peux",
    "pourquoi", "quelle", "quelles", "quels", "qu'est", "recommande",
    "salut", "sont", "tu", "une", "vous", "veux", "être", "étudier",
    # mots-outils et mots interrogatifs : une question française ordinaire
    # (« Quel diplôme faut-il pour… ») doit être reconnue même sans vocabulaire métier
    "quel", "le", "la", "des", "du", "de", "un", "au", "aux", "est", "et", "ou",
    "pour", "dans", "avec", "après", "apres", "par", "sur", "chaque", "quand",
    "faut", "il", "elle", "on", "peut", "peuvent", "doit", "dois", "puis", "ai",
    "avoir", "mon", "ma", "mes", "votre", "vos", "notre", "cette", "ce", "ces",
    "coûte", "coute", "jusqu", "entre", "année", "annee", "étudiant", "etudiant",
    "inscription", "inscrire", "diplôme", "diplome", "métiers", "metiers",
    "débouchés", "debouches", "merci",
}
ENGLISH_MARKERS = {
    "what", "which", "how", "much", "many", "does", "do", "is", "are", "the", "for",
    "i", "need", "can", "could", "my", "you", "your", "hello", "hi", "hey", "thanks",
    "fees", "cost", "costs", "program", "programs", "programme", "programmes",
    "requirements", "apply", "languages", "language", "english", "where", "when",
    "who", "why", "will", "should", "there", "any", "about", "with", "of", "to",
    "in", "after", "study", "studies", "degree", "please", "want", "would",
}
FRENCH_ACCENTS = re.compile(r"[éèêëàâçîïôûùœ]", re.I)
APOSTROPHES = re.compile(r"['’]")
CONFIDENT_THRESHOLD = 0.8


@dataclass(frozen=True)
class LanguageDetection:
    language: str
    confidence: float


def detect_language(text: str) -> LanguageDetection:
    lowered = text.lower()
    tokens = set(TOKENS.findall(lowered))
    # « l'iit », « d'inscription », « jusqu'à » : on compare aussi les morceaux élidés
    tokens |= {part for token in tokens for part in APOSTROPHES.split(token) if part}
    arabic_chars = len(ARABIC_SCRIPT.findall(text))
    latin_chars = sum(char.isascii() and char.isalpha() for char in text)
    french_hits = tokens & FRENCH_MARKERS
    tunisian_hits = (tokens & TUNISIAN_MARKERS) | set(ARABIZI_DIGIT_WORD.findall(text.lower()))

    if arabic_chars:
        if latin_chars and french_hits:
            return LanguageDetection("mixed", 0.85)
        return LanguageDetection("tn-arabic", 0.95)
    if tunisian_hits and french_hits:
        return LanguageDetection("mixed", 0.85)
    if tunisian_hits:
        return LanguageDetection("arabizi", 0.85)
    english_hits = tokens & ENGLISH_MARKERS
    if len(english_hits) >= 2 and len(english_hits) > len(french_hits):
        return LanguageDetection("en", 0.85)
    if (
        len(french_hits) >= 2
        or french_hits & {"bonjour", "salut", "merci"}
        or (french_hits and FRENCH_ACCENTS.search(lowered))
    ):
        return LanguageDetection("fr", 0.85)
    return LanguageDetection("unknown", 0.0)
