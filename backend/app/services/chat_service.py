"""Orchestration du chat visiteur : mémoire PostgreSQL (SA-26) + LLM/RAG (SA-30).

Le jeton guest (SA-25) fournit l'identité ; la fenêtre glissante et le profile_draft
sont lus/écrits en base, donc la mémoire survit à un redémarrage du backend.
"""
import json
import re

from app.agents.language import CONFIDENT_THRESHOLD, LanguageDetection, detect_language
from app.agents.profile import to_chat_language
from app.agents.prompts import SYSTEM_PROMPT
from app.agents.query_rewriter import rewrite_search_query
from app.agents.tool_selection import distinctive_words, normalize
from app.core.config import Settings, get_settings
from app.core.security import ChatPrincipal
from app.db.session import get_dict_connection
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import memory_service, tool_agent_service
from app.services.guest_service import check_guest_message_allowed
from app.services.llm_service import generate_reply
from app.services.rag_service import RetrievedChunk, program_page_name, retrieve


_HISTORY_RECALL_PATTERNS = (
    re.compile(
        r"\b(?:what|which)\s+(?:did|have)\s+you\s+(?:just\s+)?(?:say|mention|cite)\b",
        re.I,
    ),
    re.compile(r"\b(?:you\s+(?:just\s+)?(?:said|mentioned|cited))\b", re.I),
    re.compile(r"\b(?:previous|earlier|last)\s+(?:answer|response|message|source)\b", re.I),
    re.compile(r"\b(?:first|initial)\s+(?:answer|response|reply)\b", re.I),
    re.compile(r"\b(?:réponse|source|message)\s+(?:précédent(?:e)?|plus haut|d'avant)\b", re.I),
    re.compile(r"\b(?:première|premiere|premier)\s+réponse\b", re.I),
    re.compile(r"\b(?:que|ce que)\s+tu\s+(?:as\s+)?(?:dit|cité|mentionné)\b", re.I),
    re.compile(r"\b(?:as-tu|tu as)\s+(?:juste\s+)?(?:dit|cité|mentionné)\b", re.I),
    re.compile(
        r"\b(?:the\s+)?(?:first|second|third|last)\s+(?:one|item|option|path|program)\b"
        r".*\b(?:you\s+)?(?:mentioned|said|cited)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:premier|première|deuxième|second|seconde|troisième|dernier|dernière)\b"
        r".*\bque tu as\s+(?:dit|cité|mentionné)\b",
        re.I,
    ),
)
_ORDINAL_PATTERNS = (
    (re.compile(r"\b(?:premier|première|first|1st)\b", re.I), 1),
    (re.compile(r"\b(?:deuxi[eè]me|seconde?|2(?:e|ème|nd)?)\b", re.I), 2),
    (re.compile(r"\b(?:troisi[eè]me|third|3(?:e|ème|rd)?)\b", re.I), 3),
)
_LIST_ITEM_PATTERN = re.compile(r"(?m)^\s*(?:\d+[.)]|[-*])\s+(.+?)\s*$")
_CITATION_PATTERN = re.compile(r"\[(\d+)\]")
_FRENCH_RECALL_MARKERS = re.compile(
    r"\b(?:quel(?:le|s|les)?|était|etait|tu|cité|cite|précédent(?:e)?|"
    r"precedent(?:e)?|première|premiere|réponse|reponse)\b",
    re.I,
)


def _is_history_recall_request(message: str) -> bool:
    return any(pattern.search(message) for pattern in _HISTORY_RECALL_PATTERNS)


def _is_prior_source_question(message: str) -> bool:
    return (
        _is_history_recall_request(message)
        and re.search(r"\b(?:source|document|citation)\b", message, re.I) is not None
    )


def _is_first_response_reference(message: str) -> bool:
    return re.search(
        r"\b(?:first|initial)\s+(?:answer|response|reply)\b|"
        r"\b(?:première|premiere|premier)\s+réponse\b",
        message,
        re.I,
    ) is not None


def _target_assistant_message(message: str, history: list[dict]) -> dict | None:
    assistant_messages = [
        row for row in history[:-1] if row.get("role") == "assistant"
    ]
    if not assistant_messages:
        return None
    if _is_first_response_reference(message):
        return assistant_messages[0]
    return assistant_messages[-1]


def _history_recall_answer(message: str, history: list[dict], language: str) -> str | None:
    if not _is_history_recall_request(message):
        return None

    target = _target_assistant_message(message, history)
    if target is None:
        return None

    if language not in {"fr", "en"}:
        previous_language = target.get("language")
        if previous_language in {"fr", "en"}:
            language = previous_language
        elif _FRENCH_RECALL_MARKERS.search(message):
            language = "fr"
        else:
            return None

    content = target.get("content", "")
    if _is_prior_source_question(message):
        response_label = (
            "ma première réponse"
            if _is_first_response_reference(message)
            else "ma réponse précédente"
        )
        source_rows = target.get("sources")
        citations = list(
            dict.fromkeys(int(value) for value in _CITATION_PATTERN.findall(content))
        )
        cited_sources = []
        if isinstance(source_rows, list):
            for citation in citations:
                if citation < 1 or citation > len(source_rows):
                    continue
                source = source_rows[citation - 1]
                if isinstance(source, dict):
                    title = source.get("title")
                    if isinstance(title, str) and title:
                        cited_sources.append(f"[{citation}] {title}")
            if not cited_sources:
                cited_sources.extend(
                    source["title"]
                    for source in source_rows
                    if isinstance(source, dict)
                    and isinstance(source.get("title"), str)
                    and source["title"].casefold() in content.casefold()
                )
        if cited_sources:
            joined = "; ".join(cited_sources)
            if language == "fr":
                return f"Dans {response_label}, j'ai cité : {joined}."
            return f"In that reply, I cited: {joined}."
        if not citations:
            if language == "fr":
                return f"Dans {response_label}, je n'ai cité aucune source."
            return "I didn't cite a source in that reply."

    for pattern, index in _ORDINAL_PATTERNS:
        if pattern.search(message):
            items = _LIST_ITEM_PATTERN.findall(content)
            if index <= len(items):
                if language == "fr":
                    ordinal = ("premier", "deuxième", "troisième")[index - 1]
                    return f"Le {ordinal} parcours que j'ai cité était : {items[index - 1]}"
                ordinal = ("first", "second", "third")[index - 1]
                return f"The {ordinal} item I mentioned was: {items[index - 1]}"
    return None


def _language_directive(detection: LanguageDetection, *, reply_in_dialect: bool) -> str:
    if detection.confidence < CONFIDENT_THRESHOLD:
        return (
            "\nThe student's language was not identified with confidence: it may be "
            "Arabizi, English, or French with typos. Work out what they want from the "
            "message and the conversation, and answer it. Reply in English if they "
            "wrote in English, otherwise in clear, simple French. Ask a short "
            "clarifying question in French only if the request is truly unintelligible."
        )
    if detection.language == "fr":
        return "\nThe student wrote in French. Reply in French."
    if detection.language == "en":
        return (
            "\nThe student wrote in English. Reply in English, even though the "
            "conversation history and the official sources are in French: "
            "translate the facts, keep program names as written in the sources."
        )
    if reply_in_dialect:
        return (
            f"\nDetected student language: {detection.language}. Reply in the same "
            "language and script as the student; keep program names and technical "
            "terms in French. If you cannot write it naturally, reply in French."
        )
    script = "Arabic script" if detection.language == "tn-arabic" else "Arabizi"
    return (
        f"\nThe student wrote in Tunisian Arabic ({script}), possibly mixed with "
        "French. Understand the dialect, then reply in clear, simple French. Do "
        "not try to write Tunisian dialect, Arabizi, or Arabic."
    )


def _interpretation_directive(search_query: str | None) -> str:
    if not search_query:
        return ""
    return (
        "\nThe student's request was interpreted as: "
        f"<interpreted_request>{search_query}</interpreted_request>\n"
        "Use this to understand what they want. If it contradicts the student's "
        "own message, trust the message."
    )


def _should_rewrite_query(settings: Settings, detection: LanguageDetection, prior_history: list[dict]) -> bool:
    """Une question française sans historique est déjà une bonne requête : on
    évite l'appel LLM supplémentaire. Le reste (dialecte, arabizi, langue
    inconnue, question de suivi) passe par la reformulation."""
    if not settings.rag_query_rewrite:
        return False
    return not (detection.language == "fr" and not prior_history)


_GREETING_OR_ACK = re.compile(
    r"\b(?:bonjour|bonsoir|salut|merci|hello|hi|thanks|thank you|aslema|ahla|ya3tik saha|y3aychek|"
    r"ok|okay|d accord|parfait|super|عسلامة|السلام|شكرا|يعطيك الصحة)\b"
)
# Mots qui ouvrent une question (français, anglais, tunisien en arabizi ou en arabe), sur le
# texte normalisé. « ou » et « qui » en sont exclus : trop souvent conjonction ou relatif.
_QUESTION_WORD = re.compile(
    r"\b(?:quel|quels|quelle|quelles|combien|comment|pourquoi|quand|quoi|est ce|existe t il|"
    r"y a t il|what|how|which|when|where|who|why|is there|are there|do you|does|can i|"
    r"chnowa|chneya|chnia|chnou|kifech|kifach|9adech|9adeh|wa9tech|chkoun|win|fama|famma|"
    r"شنوة|شنو|قداش|كيفاش|وقتاش|شكون|وين|فما|كم|كيف|متى|هل)\b"
)


def _asks_for_information(message: str) -> bool:
    """Le message est-il une vraie question (et pas bonjour, merci, ni une simple déclaration) ?"""
    words = re.findall(r"\w+", message)
    normalized = normalize(message)
    if _GREETING_OR_ACK.search(normalized) and len(words) <= 5:
        return False
    return "?" in message or "؟" in message or _QUESTION_WORD.search(normalized) is not None


def _no_source_fallback(
    *,
    rag_enabled: bool,
    sources: list[RetrievedChunk],
    tool_step: tool_agent_service.ToolStep,
    history_recall: bool,
    message: str,
) -> bool:
    """Une vraie question, sans passage fiable ni apport de l'étape outils.

    Une consigne d'outil (permission refusée, confirmation, programme à préciser) demande
    encore le LLM : seul le cas où rien n'a été trouvé reçoit la phrase fixe.
    """
    return (rag_enabled and not sources and not tool_step.contributes and not history_recall
            and _asks_for_information(message))


def _only_unnamed_program_pages(sources: list[RetrievedChunk], texts: list[str | None]) -> bool:
    """Tous les passages sont des fiches de formation, et la question n'en nomme aucune.

    Les règles n'ont reconnu aucune formation du catalogue, mais certaines fiches (« Big Data »)
    n'y figurent pas : si la question cite la formation d'une fiche trouvée, le LLM répond.
    """
    asked = set().union(*(distinctive_words(text) for text in texts if text))
    for source in sources:
        name = program_page_name(source)
        if name is None or distinctive_words(name) & asked:
            return False
    return True


def no_source_sentence(language: str, *, ask_program: bool = False) -> str:
    """Phrase écrite par le Backend quand aucun document officiel ne répond (pas par le LLM).

    `ask_program` : la question porte sur un détail de formation (frais, conditions…) sans
    nommer la formation ; on invite à la préciser plutôt que de clore la discussion.
    """
    if language == "en":
        if ask_program:
            return ("I could not find this information in the official documents. If your question "
                    "is about one of our programs, tell me which program and which school, and I "
                    "will give you the official information.")
        return ("I could not find this information in the official documents. Please contact the "
                "school's admissions office to confirm it.")
    if ask_program:
        return ("Je n'ai pas trouvé cette information dans les documents officiels. Si votre question "
                "porte sur une de nos formations, précisez laquelle et dans quelle école : je vous "
                "donnerai les informations officielles.")
    return ("Je n'ai pas trouvé cette information dans les documents officiels : contactez le service "
            "des admissions de l'école pour la confirmer.")


def _rag_directive(
    sources: list[RetrievedChunk],
    rag_enabled: bool,
    *,
    history_recall: bool = False,
) -> str:
    if history_recall:
        return (
            "\nThis is a question about earlier conversation, not a new factual "
            "question. Answer from recent conversation history only. Do not cite "
            "or rely on sources retrieved for other turns. If asked about a prior "
            "citation, report it as it appeared in the earlier assistant reply."
        )
    if not rag_enabled:
        return (
            "\nThe official-document retrieval system is disabled. Do not answer "
            "school-specific factual questions as verified facts."
        )
    if not sources:
        return (
            "\nNo relevant official-document excerpts were found for this "
            "question. Do not answer school-specific factual questions from "
            "memory; explain that the school must confirm the information."
        )
    excerpts = "\n\n".join(
        f"[{index}] Source: {source.title}; file: {source.origin}; "
        f"page: {source.page if source.page is not None else 'n/a'}\n"
        f"<excerpt>{source.content}</excerpt>"
        for index, source in enumerate(sources, start=1)
    )
    return (
        "\nUse the following retrieved official-document excerpts as "
        "evidence. Cite supporting excerpts only as [1], [2], etc.: never copy "
        "the source, file or page lines into the reply (the interface shows the "
        "sources). If they do not answer the question, say so and do not infer "
        "missing facts.\n\n"
        f"<retrieved_sources>\n{excerpts}\n</retrieved_sources>"
    )


_URL = re.compile(r"(?:https?://|www\.)[^\s)\]>]+", re.I)
_SOURCE_METADATA_LINE = re.compile(
    r"^\s*(?:\[\d+\]\s*)?source\s*:.*\b(?:file|fichier)\s*:", re.I
)


# Le modèle recopie parfois son prompt système (profil interne, consignes) : on l'enlève.
_PROMPT_BLOCK = re.compile(r"<(profile_draft|tool_result)\b[^>]*>.*?</\1>", re.S | re.I)
_OPEN_PROMPT_BLOCK = re.compile(r"<(?:profile_draft|tool_result)\b.*\Z", re.S | re.I)
_PROMPT_LEAK_LINE = re.compile(
    r"profile_draft|tool_result|visitor profile extracted|profil (?:du )?visiteur extrait|internal context|"
    r"never quote or display|i will respond in (?:english|french)|\bthe backend\b|\ble backend\b|"
    r"\bsystem prompt\b|preregistration_workflow|appointment_workflow|agent_preregistration",
    re.I,
)


def strip_prompt_leak(text: str) -> str:
    """Retire d'un texte déjà enregistré ce qui recopie le prompt (profil interne, consignes).

    Sert à l'affichage de l'historique : des réponses stockées avant le garde-fou de
    _clean_reply peuvent encore contenir ces fuites.
    """
    text = _OPEN_PROMPT_BLOCK.sub("", _PROMPT_BLOCK.sub("", text or ""))
    kept = [line for line in text.splitlines() if not _PROMPT_LEAK_LINE.search(line)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def _clean_reply(reply: str, sources: list[RetrievedChunk]) -> str:
    """Garde-fou déterministe sur la réponse du LLM.

    Les petits modèles ignorent parfois les consignes du prompt : on retire les
    lignes qui recopient les métadonnées des extraits (« [1] Source : … ; file : … »)
    et celles qui citent une URL absente des extraits (URL inventée).
    """
    known = " ".join(source.content for source in sources).casefold()
    reply = _PROMPT_BLOCK.sub("", reply)
    reply = _OPEN_PROMPT_BLOCK.sub("", reply)
    kept = []
    for line in reply.splitlines():
        if _SOURCE_METADATA_LINE.match(line) or _PROMPT_LEAK_LINE.search(line):
            continue
        urls = _URL.findall(line)
        if any(url.rstrip(".,;:!?").casefold() not in known for url in urls):
            continue
        kept.append(line)
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return cleaned or reply


def _profile_directive(profile_draft: dict) -> str:
    # L'état des parcours guidés (SA-76) n'est pas un profil : le LLM n'en a pas besoin.
    profile_draft = {key: value for key, value in (profile_draft or {}).items()
                     if key not in tool_agent_service.tools.WORKFLOW_KEYS}
    if not profile_draft:
        return ""
    return (
        "\nVisitor profile extracted so far (may be incomplete, never invent the "
        "missing parts). It is internal context for personalizing the answer: "
        "never quote or display it."
        f"\n<profile_draft>\n{json.dumps(profile_draft, ensure_ascii=False)}\n</profile_draft>"
    )


async def send_message(request: ChatRequest, principal: ChatPrincipal | str) -> ChatResponse:
    settings = get_settings()
    detection = detect_language(request.message)
    chat_language = to_chat_language(detection.language)
    signals = memory_service.collect_profile_signals(request.message, detection.language)
    if isinstance(principal, str):
        guest_session_id, candidate_id, actor_role = principal, None, "guest"
    else:
        guest_session_id = principal.guest_session.id if principal.guest_session else None
        candidate_id = str(principal.candidate_id) if principal.candidate_id else None
        actor_role = principal.role.value

    with get_dict_connection() as connection:
        messages_remaining = (
            check_guest_message_allowed(connection, guest_session_id)
            if guest_session_id is not None else None
        )
        conversation = memory_service.get_or_create_conversation(
            connection,
            guest_session_id=guest_session_id,
            candidate_id=candidate_id,
            conversation_id=request.session_id,
            new_conversation=request.new_conversation,
        )
        conversation_id = str(conversation["id"])
        memory_service.save_message(connection, conversation_id, "user", request.message,
                                    language=chat_language, profile_updates=signals)
        profile_draft = memory_service.update_profile_draft(connection, conversation_id, signals)
        history, _ = memory_service.get_recent_context(connection, conversation_id)

    history_recall = _is_history_recall_request(request.message)
    reply = _history_recall_answer(request.message, history, detection.language)
    llm_history = memory_service.history_to_llm_messages(history)

    sources: list[RetrievedChunk] = []
    search_query: str | None = None
    workflow_step = tool_agent_service.expects_workflow_step(profile_draft, request.message, actor_role)
    if settings.rag_enabled and not history_recall and not workflow_step:
        prior_history = history[:-1] if history and history[-1].get("role") == "user" else history
        if _should_rewrite_query(settings, detection, prior_history):
            search_query = await rewrite_search_query(
                request.message, prior_history, settings=settings
            )
        queries = [request.message, search_query] if search_query else request.message
        sources = await retrieve(queries, settings=settings)

    # SA-62 : l'agent identifie le besoin, choisit un outil métier et l'exécute.
    tool_step = tool_agent_service.ToolStep()
    if reply is None and not history_recall:
        tool_step = await tool_agent_service.run_tool_step(
            message=request.message, search_query=search_query, history=history,
            conversation_id=conversation_id, settings=settings, connect=get_dict_connection,
            guest_session_id=guest_session_id, candidate_id=candidate_id,
            actor_role=actor_role, language=detection.language, workflow_state=profile_draft,
        )

    if reply is None and tool_step.reply is not None:
        # SA-76 : étape d'un parcours guidé, écrite par le Backend. Pas de LLM ni de sources RAG :
        # la question posée au candidat doit être exacte et ne rien inventer.
        reply = tool_step.reply
        sources = []
        if tool_step.confirmation_question:
            reply = f"{reply}\n\n{tool_step.confirmation_question}"

    if (reply is None and tool_step.program_question and sources and not tool_step.contributes
            and _only_unnamed_program_pages(sources, [request.message, search_query])):
        # « Quelles sont les conditions d'admission ? » sans formation : les passages trouvés
        # sont les fiches d'une formation prise au hasard. Le LLM répondrait sur celle-là ;
        # le Backend demande plutôt laquelle. (Un document général, lui, peut répondre.)
        reply, sources = tool_step.program_question, []
        if tool_step.reminder:
            reply = f"{reply}\n\n{tool_step.reminder}"

    if reply is None and _no_source_fallback(
        rag_enabled=settings.rag_enabled, sources=sources, tool_step=tool_step,
        history_recall=history_recall, message=request.message,
    ):
        # Tâche RAG 3 : une vraie question, mais aucun passage fiable (score sous
        # RAG_MIN_SIMILARITY) ni donnée d'un outil. La réponse est une phrase fixe du
        # Backend : pas d'appel au LLM, donc rien d'inventé.
        reply = no_source_sentence(detection.language,
                                   ask_program=bool(tool_step.program_question))
        if tool_step.reminder:
            reply = f"{reply}\n\n{tool_step.reminder}"

    if reply is None:
        # La consigne de langue vient en dernier : les petits modèles suivent surtout la
        # fin du prompt, et les extraits (en français) placés avant l'emporteraient sinon.
        system_prompt = (SYSTEM_PROMPT
                         + _interpretation_directive(search_query)
                         + _rag_directive(
                             sources,
                             settings.rag_enabled,
                             history_recall=history_recall,
                         )
                         + tool_step.hint
                         + tool_step.directive
                         + _profile_directive(profile_draft)
                         + _language_directive(
                             detection, reply_in_dialect=settings.llm_reply_in_dialect
                         ))
        messages = [{"role": "system", "content": system_prompt}, *llm_history]
        reply = tool_agent_service.strip_tool_mentions(
            _clean_reply(await generate_reply(messages), sources)
        )
        if tool_step.reminder:
            reply = f"{reply}\n\n{tool_step.reminder}"
        if tool_step.confirmation_question:
            # SA-63 : la question de confirmation est écrite par le Backend, pas par le modèle.
            reply = f"{reply}\n\n{tool_step.confirmation_question}"

    sources_payload = [
        {"source_id": source.source_id, "title": source.title,
         "origin": source.origin, "page": source.page}
        for source in sources
    ]
    with get_dict_connection() as connection:
        saved = memory_service.save_message(connection, conversation_id, "assistant", reply,
                                            language=chat_language, sources=sources_payload,
                                            next_action=tool_step.next_action)
        tool_agent_service.link_agent_run(connection, saved, tool_step.agent_run_id)

    return ChatResponse(
        session_id=conversation_id,
        reply=reply,
        language=detection.language,
        sources=sources_payload,
        profile_updates=profile_draft,
        messages_remaining=messages_remaining,
        next_action=tool_step.next_action,
        tools_used=tool_step.tools_used,
        pending_action=tool_step.pending_action,
    )
