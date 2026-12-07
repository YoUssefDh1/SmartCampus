"""Tests SA-28 : inscription, connexion, rotation des jetons, RBAC et périmètre école.

Le contrôle d'accès passe par l'Actor (get_current_actor / require_roles) : périmètre école via
Actor.can_manage_institution, propriété des ressources vérifiée dans chaque service.
"""
import uuid

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.core.errors import ForbiddenError
from app.core.security import Actor, require_roles
from app.db.session import get_dict_connection
from app.main import app
from app.models.user import Role
from app.services import catalog_service
from tests.conftest import TEST_PASSWORD, random_email, requires_db

client = TestClient(app, raise_server_exceptions=False)


# --- Route de test pour le RBAC (même procédé que test_guest_sessions.py) ---

@app.get("/_test/staff-only")
def _staff_only_route(actor: Actor = Depends(require_roles(Role.IIT_MANAGER, Role.DIRECTION))):
    return {"role": actor.role.value, "school": actor.institution_code}


def _register(email: str | None = None, full_name: str = "John Doe",
              password: str = TEST_PASSWORD):
    return client.post("/api/v1/auth/register", json={
        "email": email or random_email(), "password": password, "full_name": full_name,
    })


def _login(email: str, password: str = TEST_PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# --- Inscription ---

@requires_db
def test_register_creates_candidate_and_profile():
    email = random_email()
    response = _register(email=email, full_name="John Doe")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == email
    assert body["full_name"] == "John Doe"
    assert body["role"] == "candidate"
    assert body["school_scope"] is None
    assert body["is_active"] is True
    assert body["created_at"]

    with get_dict_connection() as connection:
        profile = connection.execute(
            "SELECT 1 FROM candidate_profile WHERE user_id = %s", (body["id"],)
        ).fetchone()
        connection.execute("DELETE FROM app_user WHERE id = %s", (body["id"],))
    assert profile is not None


@requires_db
def test_register_stores_an_argon2_hash_never_the_password():
    response = _register()
    with get_dict_connection() as connection:
        row = connection.execute("SELECT password_hash FROM app_user WHERE id = %s",
                                 (response.json()["id"],)).fetchone()
        connection.execute("DELETE FROM app_user WHERE id = %s", (response.json()["id"],))

    assert row["password_hash"].startswith("$argon2id$")
    assert TEST_PASSWORD not in row["password_hash"]


@requires_db
def test_register_duplicate_email_conflicts_regardless_of_case():
    email = random_email()
    first = _register(email=email)
    assert first.status_code == 201

    second = client.post("/api/v1/auth/register", json={
        "email": email.upper(), "password": TEST_PASSWORD, "full_name": "John Doe"})
    try:
        assert second.status_code == 409
        assert second.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"
    finally:
        with get_dict_connection() as connection:
            connection.execute("DELETE FROM app_user WHERE id = %s", (first.json()["id"],))


@pytest.mark.parametrize("payload,field", [
    ({"email": "not-an-email", "password": TEST_PASSWORD, "full_name": "John Doe"}, "email"),
    ({"email": "john@example.com", "password": "short", "full_name": "John Doe"}, "password"),
    ({"email": "john@example.com", "password": TEST_PASSWORD, "full_name": "John"}, "full_name"),
])
def test_register_rejects_invalid_payload(payload, field):
    response = client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert field in [detail["field"] for detail in error["details"]]


# --- Connexion ---

@requires_db
def test_login_returns_tokens_and_user(candidate):
    response = _login(candidate["email"])

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["access_token"] and body["refresh_token"]
    assert body["user"]["id"] == candidate["id"]
    assert body["user"]["role"] == "candidate"


@requires_db
def test_login_rejects_wrong_password_and_unknown_email(candidate):
    wrong = _login(candidate["email"], "WrongPassword123!")
    unknown = _login(random_email())

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"


@requires_db
def test_login_rejects_disabled_account(candidate):
    with get_dict_connection() as connection:
        connection.execute("UPDATE app_user SET is_active = false WHERE id = %s", (candidate["id"],))

    response = _login(candidate["email"])

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "ACCOUNT_DISABLED"


# --- Renouvellement (rotation) ---

@requires_db
def test_refresh_rotates_and_revokes_the_previous_token(candidate):
    issued = _login(candidate["email"]).json()

    first = client.post("/api/v1/auth/refresh", json={"refresh_token": issued["refresh_token"]})
    assert first.status_code == 200, first.text
    rotated = first.json()
    assert rotated["refresh_token"] != issued["refresh_token"]
    assert rotated["access_token"]

    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": issued["refresh_token"]})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"

    with get_dict_connection() as connection:
        stored = connection.execute(
            "SELECT revoked_at, replaced_by_id FROM refresh_token "
            "WHERE user_id = %s AND replaced_by_id IS NOT NULL", (candidate["id"],)).fetchall()
    assert len(stored) == 1
    assert stored[0]["revoked_at"] is not None
    assert stored[0]["replaced_by_id"] is not None


@requires_db
def test_refresh_rejects_an_unknown_token():
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": "inconnu"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"


@requires_db
def test_refreshed_access_token_authenticates_me(candidate):
    rotated = client.post("/api/v1/auth/refresh",
                          json={"refresh_token": _login(candidate["email"]).json()["refresh_token"]})

    response = client.get("/api/v1/auth/me", headers=_auth(rotated.json()["access_token"]))

    assert response.status_code == 200
    assert response.json()["id"] == candidate["id"]


# --- GET /me ---

@requires_db
def test_me_returns_the_connected_account(candidate):
    token = _login(candidate["email"]).json()["access_token"]

    response = client.get("/api/v1/auth/me", headers=_auth(token))

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == candidate["email"]
    assert body["full_name"] == "John Doe"
    assert body["role"] == "candidate"


def test_me_requires_a_token():
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


@requires_db
def test_me_rejects_a_guest_token(guest):
    response = client.get("/api/v1/auth/me", headers=guest.headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@requires_db
def test_me_rejects_a_disabled_account(candidate):
    token = _login(candidate["email"]).json()["access_token"]
    with get_dict_connection() as connection:
        connection.execute("UPDATE app_user SET is_active = false WHERE id = %s", (candidate["id"],))

    response = client.get("/api/v1/auth/me", headers=_auth(token))

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "ACCOUNT_DISABLED"


# --- RBAC : require_roles ---

@requires_db
def test_require_roles_allows_listed_roles(make_account):
    manager = make_account(Role.IIT_MANAGER.value, "iit")
    token = _login(manager.email).json()["access_token"]

    response = client.get("/_test/staff-only", headers=_auth(token))

    assert response.status_code == 200
    assert response.json() == {"role": "iit_manager", "school": "IIT"}


@requires_db
def test_require_roles_denies_other_roles(make_account):
    interviewer = make_account(Role.INTERVIEWER.value)
    token = _login(interviewer.email).json()["access_token"]

    response = client.get("/_test/staff-only", headers=_auth(token))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@requires_db
def test_require_roles_lets_admin_through(make_account):
    admin = make_account(Role.ADMIN.value)
    token = _login(admin.email).json()["access_token"]

    response = client.get("/_test/staff-only", headers=_auth(token))

    assert response.status_code == 200


@requires_db
def test_require_roles_rejects_guest_tokens(guest):
    response = client.get("/_test/staff-only", headers=guest.headers)

    assert response.status_code == 403


# --- Périmètre : propriété de la ressource et école ---

def _actor(account) -> Actor:
    """L'Actor que get_current_actor construit pour ce compte (même requête que _staff_actor)."""
    with get_dict_connection() as connection:
        row = connection.execute(
            """SELECT u.role, u.institution_id, i.code
                 FROM app_user u LEFT JOIN institution i ON i.id = u.institution_id
                WHERE u.id = %s""", (account.id,)).fetchone()
    return Actor(uuid.UUID(str(account.id)), Role(row["role"]), row["institution_id"], row["code"])


def _institution_id(code: str):
    with get_dict_connection() as connection:
        return connection.execute("SELECT id FROM institution WHERE code = %s", (code,)).fetchone()["id"]


@requires_db
def test_resource_ownership_allows_owner_and_denies_another_candidate(candidate):
    stranger = _register()
    stranger_token = _login(stranger.json()["email"]).json()["access_token"]
    with get_dict_connection() as connection:
        document_id = connection.execute(
            """INSERT INTO candidate_document
                   (candidate_id, doc_type, original_filename, storage_path, mime_type, size_bytes)
               VALUES (%s, 'transcript', 'releve.pdf', %s, 'application/pdf', 10)
               RETURNING id""",
            (candidate["id"], f"rbac-test/{uuid.uuid4()}.pdf"),
        ).fetchone()["id"]
    try:
        url = f"/api/v1/candidates/me/documents/{document_id}"
        assert client.get(url, headers=candidate["headers"]).status_code == 200

        response = client.get(url, headers=_auth(stranger_token))
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"
    finally:
        with get_dict_connection() as connection:
            connection.execute("DELETE FROM candidate_document WHERE id = %s", (document_id,))
            connection.execute("DELETE FROM app_user WHERE id = %s", (stranger.json()["id"],))


@requires_db
def test_school_scope_isolates_iit_from_isb(make_account):
    iit, isb = _institution_id("IIT"), _institution_id("ISB")
    iit_manager = _actor(make_account(Role.IIT_MANAGER.value, "iit"))
    isb_manager = _actor(make_account(Role.ISB_MANAGER.value, "isb"))
    admin = _actor(make_account(Role.ADMIN.value))

    assert iit_manager.can_manage_institution(iit) is True
    assert admin.can_manage_institution(isb) is True
    assert iit_manager.scoped_institution_id() == iit
    assert admin.scoped_institution_id() is None
    with pytest.raises(ForbiddenError):
        catalog_service.ensure_can_manage(iit_manager, isb)
    with pytest.raises(ForbiddenError):
        catalog_service.ensure_can_manage(isb_manager, iit)
    with pytest.raises(ForbiddenError):
        catalog_service.ensure_can_read(isb_manager, iit)
