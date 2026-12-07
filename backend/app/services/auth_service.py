"""Inscription, connexion et rotation des jetons de renouvellement (SA-28).

Aucun mot de passe en clair n'atteint la base ou les journaux : seule l'empreinte
Argon2id est stockée. Les jetons de renouvellement sont opaques et conservés hachés
dans `refresh_token`, ce qui permet de les révoquer à chaque usage (rotation).
"""
import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.errors import UniqueViolation

from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenError, UnauthorizedError, UnprocessableError
from app.core.security import create_user_access_token, hash_password, verify_password
from app.models.user import Role, UserAccount, split_full_name
from app.schemas.auth import LoginRequest, PasswordResetConfirm, RegisterRequest
from app.services import mail_service, user_service

EMAIL_TAKEN_MESSAGE = "Un compte associé à cette adresse email existe déjà."


@dataclass
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int
    refresh_token_id: str


def _token_hash(refresh_token: str) -> str:
    """Le jeton de renouvellement est aléatoire : une empreinte SHA-256 suffit."""
    return hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()


def _issue_tokens(connection: psycopg.Connection, user: UserAccount) -> IssuedTokens:
    settings = get_settings()
    refresh_token = secrets.token_urlsafe(48)
    token_id = user_service.store_refresh_token(
        connection,
        user_id=user.id,
        token_hash=_token_hash(refresh_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days),
    )
    return IssuedTokens(
        access_token=create_user_access_token(user),
        refresh_token=refresh_token,
        expires_in=settings.access_token_minutes * 60,
        refresh_token_id=token_id,
    )


def register_candidate(connection: psycopg.Connection, request: RegisterRequest) -> UserAccount:
    if user_service.email_exists(connection, request.email):
        raise ConflictError(EMAIL_TAKEN_MESSAGE, code="EMAIL_ALREADY_EXISTS")

    first_name, last_name = split_full_name(request.full_name)
    try:
        return user_service.create_account(
            connection,
            email=request.email,
            password_hash=hash_password(request.password),
            first_name=first_name,
            last_name=last_name,
            role=Role.CANDIDATE.value,
        )
    except UniqueViolation:  # deux inscriptions simultanées sur le même email
        raise ConflictError(EMAIL_TAKEN_MESSAGE, code="EMAIL_ALREADY_EXISTS")


def login(connection: psycopg.Connection, request: LoginRequest) -> tuple[UserAccount, IssuedTokens]:
    credentials = user_service.fetch_credentials(connection, request.email)
    if credentials is None or not verify_password(request.password, credentials[1]):
        raise UnauthorizedError("Identifiants d'authentification invalides.",
                                code="INVALID_CREDENTIALS")

    user = credentials[0]
    if not user.is_active:
        raise UnauthorizedError("Ce compte a été désactivé.", code="ACCOUNT_DISABLED")

    user_service.mark_login(connection, user.id)
    return user, _issue_tokens(connection, user)


def logout(connection: psycopg.Connection, refresh_token: str) -> None:
    """Revoke the session's refresh token. Idempotent and silent: an unknown, expired or
    already revoked token gives the same answer, so the call reveals nothing."""
    stored = user_service.fetch_refresh_token(connection, _token_hash(refresh_token))
    if stored is not None and stored["revoked_at"] is None:
        user_service.revoke_refresh_token(connection, str(stored["id"]))


def refresh_tokens(connection: psycopg.Connection, refresh_token: str) -> IssuedTokens:
    stored = user_service.fetch_refresh_token(connection, _token_hash(refresh_token))
    if stored is None or stored["revoked_at"] is not None:
        raise UnauthorizedError("Jeton de renouvellement invalide ou déjà utilisé.",
                                code="INVALID_REFRESH_TOKEN")
    if stored["expires_at"] <= datetime.now(timezone.utc):
        raise UnauthorizedError("Jeton de renouvellement expiré. Veuillez vous reconnecter.",
                                code="INVALID_REFRESH_TOKEN")

    user = user_service.fetch_user_by_id(connection, str(stored["user_id"]))
    if user is None:
        raise UnauthorizedError("Compte introuvable.")
    if not user.is_active:
        raise UnauthorizedError("Ce compte a été désactivé.", code="ACCOUNT_DISABLED")

    with connection.transaction():
        tokens = _issue_tokens(connection, user)
        user_service.revoke_refresh_token(connection, str(stored["id"]),
                                         replaced_by_id=tokens.refresh_token_id)
    return tokens


# --- Password reset -------------------------------------------------------------------------

_RESET_PER_HOUR = 3


def request_password_reset(connection: psycopg.Connection, email: str) -> None:
    """Always silent: the answer is the same whether or not the address has an account."""
    credentials = user_service.fetch_credentials(connection, email)
    if credentials is None or not credentials[0].is_active:
        return
    user = credentials[0]
    recent = connection.execute(
        "SELECT count(*) AS n FROM password_reset_token "
        "WHERE user_id = %s AND created_at > now() - interval '1 hour'",
        (user.id,),
    ).fetchone()["n"]
    if recent >= _RESET_PER_HOUR:
        return
    settings = get_settings()
    token = secrets.token_urlsafe(32)
    with connection.transaction():
        connection.execute(
            "UPDATE password_reset_token SET used_at = now() WHERE user_id = %s AND used_at IS NULL",
            (user.id,),
        )
        connection.execute(
            "INSERT INTO password_reset_token (user_id, token_hash, expires_at) VALUES (%s, %s, %s)",
            (user.id, _token_hash(token),
             datetime.now(timezone.utc) + timedelta(minutes=settings.password_reset_minutes)),
        )
    link = f"{settings.frontend_base_url.rstrip('/')}/reinitialiser?token={token}"
    mail_service.send_mail(
        user.email,
        "Réinitialisez votre mot de passe SmartCampus",
        f"Bonjour,\n\nPour choisir un nouveau mot de passe, ouvrez ce lien (valable "
        f"{settings.password_reset_minutes} minutes) :\n{link}\n\n"
        "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message : votre mot de passe "
        "reste inchangé.",
    )


def check_password_reset(connection: psycopg.Connection, token: str) -> None:
    """Le lien est-il encore valable ? Vérifié à l'ouverture de la page, avant toute saisie."""
    valid = connection.execute(
        "SELECT 1 FROM password_reset_token WHERE token_hash = %s AND used_at IS NULL AND expires_at > now()",
        (_token_hash(token),),
    ).fetchone()
    if valid is None:
        raise UnprocessableError(
            "Ce lien de réinitialisation est invalide ou a expiré. Demandez-en un nouveau.",
            code="INVALID_RESET_TOKEN",
        )


def confirm_password_reset(connection: psycopg.Connection, request: PasswordResetConfirm) -> None:
    with connection.transaction():
        stored = connection.execute(
            """
            SELECT id, user_id FROM password_reset_token
             WHERE token_hash = %s AND used_at IS NULL AND expires_at > now()
             FOR UPDATE
            """,
            (_token_hash(request.token),),
        ).fetchone()
        if stored is None:
            raise UnprocessableError(
                "Ce lien de réinitialisation est invalide ou a expiré. Demandez-en un nouveau.",
                code="INVALID_RESET_TOKEN",
            )
        connection.execute("UPDATE password_reset_token SET used_at = now() WHERE id = %s", (stored["id"],))
        connection.execute(
            "UPDATE app_user SET password_hash = %s WHERE id = %s",
            (hash_password(request.password), stored["user_id"]),
        )
        # Every open session ends: whoever knew the old password is signed out.
        connection.execute(
            "UPDATE refresh_token SET revoked_at = now() WHERE user_id = %s AND revoked_at IS NULL",
            (stored["user_id"],),
        )


def delete_candidate_account(connection: psycopg.Connection, user: UserAccount, password: str) -> None:
    """Right to erasure: the candidate deletes the account and everything attached to it."""
    if user.role != Role.CANDIDATE.value:
        raise ForbiddenError("Seul un compte candidat peut être supprimé depuis l'application.")
    credentials = user_service.fetch_credentials(connection, user.email)
    if credentials is None or not verify_password(password, credentials[1]):
        raise UnauthorizedError("Mot de passe incorrect.", code="INVALID_CREDENTIALS")
    from app.services import candidate_document_service  # local import: heavy module

    with connection.transaction():
        paths = [row["storage_path"] for row in connection.execute(
            "SELECT storage_path FROM candidate_document WHERE candidate_id = %s", (user.id,)
        ).fetchall()]
        connection.execute(
            """INSERT INTO audit_log (actor_type, actor_user_id, actor_label, action, entity_type, entity_id)
               VALUES ('user', NULL, 'candidate', 'account.delete', 'app_user', %s)""",
            (user.id,),
        )
        connection.execute("DELETE FROM app_user WHERE id = %s", (user.id,))
    for path in paths:
        candidate_document_service.remove_stored_file(path)
