"""Vocabulaire universitaire tunisien (écriture arabe et arabizi) -> termes français du catalogue.

Les petits modèles traduisent mal ces mots dans leur sens tunisien : « الإجازة » devient un
congé (« permission d'absence ») au lieu de la licence, « الإعلامية » devient la communication au
lieu de l'informatique, « التمريض » l'anesthésie. Ce glossaire, sans LLM, sert à deux choses :
reconnaître la formation dans le message (règles de `tool_selection`) et donner au LLM de la
reformulation le sens exact des mots présents dans le message.

Les racines sont comparées au texte normalisé (minuscules, sans accents ni hamza : `normalize`
de tool_selection), à l'intérieur des mots, pour couvrir l'article « ال » et les pluriels.
"""
from __future__ import annotations

import re
import unicodedata

# (racine, sens en français). Une racine trop courte ou trop courante (« خاص » est dans
# « اختصاص », « مالي » dans « إجمالي ») ferait des contresens : on préfère une racine plus longue.
TERMS: tuple[tuple[str, str], ...] = (
    # Diplômes et cycles
    ("اجاز", "licence"),
    ("ليسانس", "licence"),
    ("ماجستير", "master"),
    ("ماجيستير", "master"),
    ("ماستر", "master"),
    ("مهندس", "ingénieur"),
    ("هندس", "génie"),
    ("تحضيري", "préparatoire"),
    # Domaines du catalogue
    ("اعلامي", "informatique"),
    ("حاسوب", "informatique"),
    ("معمار", "architecture"),
    ("عمارة", "architecture"),
    ("مدني", "civil"),
    ("صناعي", "industriel"),
    ("ميكانيك", "mécanique"),
    ("ميكاترونيك", "mécatronique"),
    ("طرائق", "procédés"),
    ("كهرب", "électriques"),
    ("طاقة", "énergies"),
    ("طاقات", "énergies"),
    ("متجدد", "renouvelables"),
    ("تمريض", "sciences infirmières"),
    ("ممرض", "sciences infirmières"),
    ("تصرف", "gestion"),
    ("اعمال", "affaires business"),
    ("حقوق", "droit"),
    ("قانون", "droit"),
    ("اقتصاد", "sciences économiques"),
    ("تسويق", "marketing"),
    ("رقمي", "digital"),
    ("مالية", "finance"),
    ("تمويل", "finance"),
    ("محاسب", "comptabilité"),
    ("بيانات", "données data"),
    # Ce que demande l'étudiant
    ("معاليم", "frais de scolarité"),
    ("مصاريف", "frais de scolarité"),
    ("قداش", "combien"),
    ("شروط", "conditions d'admission"),
    ("قبول", "admission"),
    ("قراية", "études"),
    ("دراسة", "études"),
    ("تكوين", "formations"),
    ("اختصاص", "formations"),
    ("مواد", "matières"),
    ("تربص", "stage"),
    # Arabizi (chiffres pour les lettres arabes : 3 = ع, 9 = ق…)
    ("3lami", "informatique"),
    ("ijaz", "licence"),
    ("ijez", "licence"),
    ("tamridh", "sciences infirmières"),
    ("ma3alim", "frais de scolarité"),
    ("m3alim", "frais de scolarité"),
)


def _normalize(text: str) -> str:
    # Même normalisation que tool_selection.normalize (sans importer ce module : pas de cycle).
    # La décomposition NFKD sépare la hamza de son alif (إ -> ا + hamza), retirée ensuite.
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in text if not unicodedata.combining(char))


def matches(text: str | None) -> list[tuple[str, str]]:
    """(mot du message, sens) pour chaque mot du glossaire présent, dans l'ordre du message."""
    if not text:
        return []
    found: list[tuple[int, str, str]] = []
    for word in re.finditer(r"\w+", _normalize(text)):
        meanings = [meaning for stem, meaning in TERMS if stem in word.group()]
        if meanings:
            found.append((word.start(), word.group(), " ".join(dict.fromkeys(meanings))))
    return [(word, meaning) for _, word, meaning in sorted(found)]


def gloss(text: str | None) -> str:
    """Les termes français correspondants, à ajouter au texte analysé par les règles."""
    return " ".join(dict.fromkeys(meaning for _, meaning in matches(text)))


def rewrite_hint(text: str | None) -> str:
    """Ligne donnée au LLM de la reformulation : le sens tunisien des mots du message."""
    found = matches(text)
    if not found:
        return ""
    pairs = "; ".join(f"{word} = {meaning}" for word, meaning in found)
    return f"Meaning of Tunisian words in this message (university vocabulary): {pairs}\n"
