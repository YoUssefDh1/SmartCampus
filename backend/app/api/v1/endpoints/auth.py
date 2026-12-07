"""Routes « Auth » : session visiteur (SA-25), comptes (SA-28) et rattachement (SA-29)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.core.errors import ForbiddenError
from app.core.security import (Actor, create_guest_access_token, decode_guest_token,
                               get_current_user, require_roles)
from app.db.session import get_dict_connection
from app.models.user import Role, UserAccount
from app.schemas.auth import (AccountDeletionRequest, ClaimRequest, ClaimResponse, GuestTokenResponse, LoginRequest,
                              LoginResponse, PasswordResetCheck, PasswordResetConfirm, PasswordResetRequest, RefreshRequest, RegisterRequest, TokenPairResponse,
                              UserResponse)
from app.services import auth_service
from app.services.guest_service import claim_guest_session, create_guest_session

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/guest", response_model=GuestTokenResponse, status_code=201,
             summary="Crée une session visiteur")
def post_guest() -> GuestTokenResponse:
    """Instancie une session temporaire anonyme (UUID v4) et son JWT `role=guest` (SA-25)."""
    with get_dict_connection() as connection:
        session = create_guest_session(connection)
    return GuestTokenResponse(
        access_token=create_guest_access_token(session.id, session.expires_at),
        token_type="bearer",
        role="guest",
        session_id=session.id,
        expires_at=session.expires_at,
    )


@router.post("/register", response_model=UserResponse, status_code=201,
             summary="Crée un compte candidat")
def post_register(request: RegisterRequest) -> UserResponse:
    with get_dict_connection() as connection:
        user = auth_service.register_candidate(connection, request)
    return UserResponse.from_account(user)


@router.post("/login", response_model=LoginResponse, summary="Connexion")
def post_login(request: LoginRequest) -> LoginResponse:
    with get_dict_connection() as connection:
        user, tokens = auth_service.login(connection, request)
    return LoginResponse(access_token=tokens.access_token, refresh_token=tokens.refresh_token,
                         expires_in=tokens.expires_in, user=UserResponse.from_account(user))


@router.post("/refresh", response_model=TokenPairResponse, summary="Renouvelle le jeton")
def post_refresh(request: RefreshRequest) -> TokenPairResponse:
    """Rotation : le jeton de renouvellement présenté est révoqué et remplacé."""
    with get_dict_connection() as connection:
        tokens = auth_service.refresh_tokens(connection, request.refresh_token)
    return TokenPairResponse(access_token=tokens.access_token, refresh_token=tokens.refresh_token,
                             expires_in=tokens.expires_in)


@router.post("/logout", status_code=204, response_class=Response, summary="Déconnexion")
def post_logout(request: RefreshRequest) -> Response:
    """Révoque le jeton de renouvellement : la session ne peut plus être prolongée.
    Le jeton d'accès en cours expire de lui-même (durée courte)."""
    with get_dict_connection() as connection:
        auth_service.logout(connection, request.refresh_token)
    return Response(status_code=204)


@router.get("/me", response_model=UserResponse, summary="Compte connecté")
def get_me(current_user: UserAccount = Depends(get_current_user)) -> UserResponse:
    return UserResponse.from_account(current_user)


@router.post("/claim", response_model=ClaimResponse,
             summary="Rattache la conversation invitée au compte")
def post_claim(request: ClaimRequest,
               current_user: Actor = Depends(require_roles(Role.CANDIDATE))) -> ClaimResponse:
    """Double preuve : JWT candidat en en-tête + JWT visiteur signé dans le corps (SA-29)."""
    decode_guest_token(request.guest_token, request.guest_session_id)
    if current_user.user_id is None:
        raise ForbiddenError("Un compte candidat authentifié est requis.")
    with get_dict_connection() as connection:
        result = claim_guest_session(connection, guest_session_id=str(request.guest_session_id),
                                     candidate_id=str(current_user.user_id))
    return ClaimResponse(
        message="Session invitée rattachée au compte candidat avec succès.",
        user_id=current_user.user_id,
        claimed_conversation_ids=[UUID(conversation_id) for conversation_id in result.conversation_ids],
        transferred_messages_count=result.transferred_messages,
        merged_profile_draft=result.merged_profile,
    )


@router.post("/password-reset", status_code=202, response_class=Response,
             summary="Demande un lien de réinitialisation du mot de passe")
def post_password_reset(request: PasswordResetRequest) -> Response:
    """Réponse identique que l'adresse ait un compte ou non : rien n'est révélé."""
    with get_dict_connection() as connection:
        auth_service.request_password_reset(connection, request.email)
    return Response(status_code=202)


@router.post("/password-reset/check", status_code=204, response_class=Response,
             summary="Vérifie qu'un lien de réinitialisation est encore valable")
def post_password_reset_check(request: PasswordResetCheck) -> Response:
    with get_dict_connection() as connection:
        auth_service.check_password_reset(connection, request.token)
    return Response(status_code=204)


@router.post("/password-reset/confirm", status_code=204, response_class=Response,
             summary="Choisit un nouveau mot de passe avec le lien reçu")
def post_password_reset_confirm(request: PasswordResetConfirm) -> Response:
    with get_dict_connection() as connection:
        auth_service.confirm_password_reset(connection, request)
    return Response(status_code=204)


@router.delete("/me", status_code=204, response_class=Response, summary="Supprime son compte candidat")
def delete_me(request: AccountDeletionRequest,
              current_user: UserAccount = Depends(get_current_user)) -> Response:
    """Droit à l'effacement : le compte, les documents, les demandes et les conversations."""
    with get_dict_connection() as connection:
        auth_service.delete_candidate_account(connection, current_user, request.password)
    return Response(status_code=204)
