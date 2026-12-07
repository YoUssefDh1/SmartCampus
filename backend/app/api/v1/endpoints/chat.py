"""Routes « Conversations » : mémoire temporaire visiteur (SA-26) et réponse LLM (SA-30)."""
from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.errors import ForbiddenError, NotFoundError, NotImplementedYetError
from app.core.security import ChatPrincipal, get_current_chat_principal
from app.db.session import get_dict_connection
from app.schemas.chat import (ChatHistoryResponse, ChatRequest, ChatResponse,
                              ChatSessionListResponse)
from app.services import memory_service
from app.services.chat_service import send_message, strip_prompt_leak

router = APIRouter(prefix="/chat", tags=["Conversations"])


@router.post("/message", response_model=ChatResponse, summary="Envoyer un message texte")
async def post_message(request: ChatRequest,
                       principal: ChatPrincipal = Depends(get_current_chat_principal)) -> ChatResponse:
    return await send_message(request, principal)


@router.post("/audio", summary="Envoyer un message vocal")
def post_audio():
    # TODO (Membre 5) : remplacer par la vraie logique, via un service dans app/services/
    raise NotImplementedYetError("Route prévue mais pas encore implémentée.")


@router.get("/sessions", response_model=ChatSessionListResponse, summary="Lister ses conversations")
def get_sessions(principal: ChatPrincipal = Depends(get_current_chat_principal)) -> ChatSessionListResponse:
    with get_dict_connection() as connection:
        rows = (
            memory_service.list_candidate_conversations(connection, str(principal.candidate_id))
            if principal.candidate_id is not None
            else memory_service.list_guest_conversations(connection, principal.guest_session.id)
        )
    return ChatSessionListResponse(items=rows, total=len(rows))


@router.get("/sessions/{session_id}/history", response_model=ChatHistoryResponse, summary="Historique")
def get_sessions_session_id_history(
    session_id: UUID,
    principal: ChatPrincipal = Depends(get_current_chat_principal),
) -> ChatHistoryResponse:
    """Historique limité au propriétaire candidat ou visiteur du jeton."""
    with get_dict_connection() as connection:
        conversation = memory_service.get_conversation(connection, str(session_id))
        if conversation is None:
            raise NotFoundError("Conversation introuvable.")
        owns_as_guest = (
            principal.guest_session is not None
            and str(conversation["guest_session_id"] or "") == principal.guest_session.id
        )
        owns_as_candidate = (
            principal.candidate_id is not None
            and str(conversation["candidate_id"] or "") == str(principal.candidate_id)
        )
        if not (owns_as_guest or owns_as_candidate):
            raise ForbiddenError("Accès refusé : la conversation ne fait pas partie de votre session visiteur.")
        messages = memory_service.list_messages(connection, str(session_id))
    # Anciennes réponses enregistrées avant le garde-fou : on ne réaffiche jamais le prompt.
    messages = [
        {**message, "content": strip_prompt_leak(message["content"]) or message["content"]}
        if message["role"] == "assistant" else message
        for message in messages
    ]

    return ChatHistoryResponse(
        id=conversation["id"],
        status=conversation["status"],
        language=conversation["language"],
        started_at=conversation["started_at"],
        last_message_at=conversation["last_message_at"],
        profile_draft=conversation["profile_draft"],
        guest_session_id=conversation["guest_session_id"],
        messages=messages,
        total_messages=len(messages),
    )


@router.get("/sessions/{session_id}/summary", summary="Résumé du parcours")
def get_sessions_session_id_summary():
    # TODO (Membre 5) : remplacer par la vraie logique, via un service dans app/services/
    raise NotImplementedYetError("Route prévue mais pas encore implémentée.")
