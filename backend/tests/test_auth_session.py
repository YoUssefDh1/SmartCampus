"""Cycle de vie d'une session de compte : inscription, connexion, renouvellement, déconnexion."""
import pytest
from fastapi.testclient import TestClient

from app.db.session import get_dict_connection
from app.main import app
from tests.conftest import TEST_PASSWORD, random_email, requires_db

client = TestClient(app, raise_server_exceptions=False)
AUTH = "/api/v1/auth"
_created: list[str] = []


@pytest.fixture(autouse=True)
def _delete_accounts():
    yield
    if _created:
        with get_dict_connection() as connection:  # cascade : profil et jetons
            connection.execute("DELETE FROM app_user WHERE lower(email) = ANY(%s)", (list(_created),))
        _created.clear()


def _register_and_login() -> dict:
    email = random_email()
    _created.append(email.lower())
    registered = client.post(f"{AUTH}/register",
                             json={"email": email, "password": TEST_PASSWORD, "full_name": "Amira Ben Salah"})
    assert registered.status_code == 201, registered.text
    logged = client.post(f"{AUTH}/login", json={"email": email, "password": TEST_PASSWORD})
    assert logged.status_code == 200, logged.text
    return logged.json()


@requires_db
def test_logout_revokes_the_refresh_token():
    session = _register_and_login()
    assert session["user"]["role"] == "candidate"

    refreshed = client.post(f"{AUTH}/refresh", json={"refresh_token": session["refresh_token"]})
    assert refreshed.status_code == 200, refreshed.text
    refresh_token = refreshed.json()["refresh_token"]

    assert client.post(f"{AUTH}/logout", json={"refresh_token": refresh_token}).status_code == 204
    after = client.post(f"{AUTH}/refresh", json={"refresh_token": refresh_token})
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"


@requires_db
def test_logout_is_idempotent_and_reveals_nothing():
    session = _register_and_login()
    for token in (session["refresh_token"], session["refresh_token"], "unknown-token"):
        assert client.post(f"{AUTH}/logout", json={"refresh_token": token}).status_code == 204


@requires_db
def test_login_with_a_wrong_password_is_refused():
    session = _register_and_login()
    wrong = client.post(f"{AUTH}/login", json={"email": session["user"]["email"], "password": "wrong-password"})
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"
