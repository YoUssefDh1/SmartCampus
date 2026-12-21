"""Reformulation de la question avant la recherche RAG.

Les documents officiels sont en français. Un message en tunisien, en arabizi ou
une question de suivi (« w el frais mte3ha ? ») ne ressemble pas assez au texte
des documents pour que la recherche par embeddings les retrouve. On demande donc
au LLM une seule chose, simple même pour un petit modèle : traduire l'intention
de l'étudiant en une question française autonome. La réponse finale, elle, est
toujours générée à partir du message original.
"""
import logging
import re

from app.agents import glossary
from app.core.config import Settings
from app.core.errors import AIUnavailableError
from app.services import llm_service

logger = logging.getLogger(__name__)

NO_QUERY = "NONE"
MAX_QUERY_LENGTH = 300
HISTORY_TURNS = 4
HISTORY_MESSAGE_CHARS = 300
REWRITE_MAX_TOKENS = 80

REWRITE_PROMPT = """\
You convert a prospective student's latest message into ONE search query for a
French-language database of official university documents (programs, admission
requirements, fees, curricula, careers).

The student may write in French, English, Tunisian Arabic in Arabic script,
Arabizi (Tunisian written with Latin letters and digits: 3=ع, 7=ح, 9=ق, 5=خ,
8=غ, 2=ء), or a mix of these.

Rules:
- Write the query in French, as one complete standalone question.
- Use the conversation to resolve references such as "it", "that program",
  "w el frais?" or "and the second one?".
- Keep program names, school names and acronyms, degrees and numbers as written.
- When the meaning of Tunisian words is given, use exactly that meaning (in Tunisia,
  الإجازة is the licence degree and الإعلامية is computer science).
- Never answer the question and never add facts.
- If the message asks for no information (greeting, thanks, small talk),
  output exactly: NONE
- Output only the query, on a single line.

Examples:
Message: chneya les conditions bech nod5ol l génie informatique?
Query: Quelles sont les conditions d'admission en génie informatique ?

Message: 9adech yetkallef el master finance fel ISB?
Query: Quels sont les frais de scolarité du master en finance à l'ISB ?

Message: شنوة نجم نخدم كي نكمل big data؟
Query: Quels sont les débouchés de la formation Big Data et analyse de données ?

Message: aslema, ya3tik saha
Query: NONE
"""

_PREFIX = re.compile(r"^(?:search\s+)?(?:query|requête|requete|question)\s*:\s*", re.I)
# Certains modèles (qwen3:4b) écrivent leur raisonnement au lieu de la requête,
# même quand la réflexion est désactivée : cette sortie n'est pas utilisable.
_REASONING = re.compile(
    r"^(?:<think>|we\s+(?:are|need|have)\b|okay\b|ok,|alright\b|let'?s\b|let\s+me\b|"
    r"first,|the\s+(?:user|student|message|query)\b|here\s+is\b|here'?s\b|i\s+(?:need|will|think)\b)",
    re.I,
)


def _conversation_excerpt(history: list[dict]) -> str:
    """Les derniers échanges avant le message courant, tronqués."""
    lines = []
    for row in history[-HISTORY_TURNS * 2:]:
        role = "Student" if row.get("role") == "user" else "Assistant"
        content = " ".join(str(row.get("content", "")).split())
        if len(content) > HISTORY_MESSAGE_CHARS:
            content = content[:HISTORY_MESSAGE_CHARS] + "…"
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def parse_rewrite(raw: str) -> str | None:
    """Garde la première ligne utile de la sortie du modèle, ou None."""
    for line in raw.splitlines():
        line = _PREFIX.sub("", line.strip()).strip().strip("\"'«»` ").strip()
        if not line:
            continue
        if line.upper().rstrip(".") == NO_QUERY or _REASONING.match(line):
            return None
        if len(line) > MAX_QUERY_LENGTH:
            return None
        return line
    return None


def build_rewrite_messages(message: str, history: list[dict]) -> list[dict[str, str]]:
    """Messages EXACTS envoyes au modele de reformulation.

    Source unique : le chat (rewrite_search_query), l'evaluation (A3) et le
    fine-tuning LoRA (training/lora/prepare_data.py) l'appellent tous. Si ce format
    change, il faut regenerer les donnees d'entrainement et re-entrainer.
    """
    conversation = _conversation_excerpt(history)
    user_content = (
        (f"Conversation so far:\n{conversation}\n\n" if conversation else "")
        + glossary.rewrite_hint(message)
        + f"Message: {message}\nQuery:"
    )
    return [
        {"role": "system", "content": REWRITE_PROMPT},
        {"role": "user", "content": user_content},
    ]


async def rewrite_search_query(
    message: str,
    history: list[dict],
    *,
    settings: Settings,
) -> str | None:
    """Question française autonome pour la recherche, ou None.

    `history` contient les échanges précédents (sans le message courant).
    Toute erreur du modèle renvoie None : la recherche se fait alors avec le
    message original, comme avant.
    """
    if settings.rag_rewrite_model:
        settings = settings.model_copy(update={"llm_model": settings.rag_rewrite_model})
    try:
        raw = await llm_service.generate_reply(
            build_rewrite_messages(message, history),
            settings=settings,
            temperature=0,
            max_tokens=REWRITE_MAX_TOKENS,
        )
    except AIUnavailableError:
        logger.warning("Query rewrite failed; searching with the original message.")
        return None

    query = parse_rewrite(raw)
    if query and query.casefold() == message.strip().casefold():
        return None
    return query
