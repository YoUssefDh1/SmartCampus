"""Configuration des tests et fixtures partagées (sessions visiteur, comptes jetables).

Les tests du catalogue utilisent la base PostgreSQL de DATABASE_URL
(migrations + seed appliqués) ; ils sont ignorés si la base est injoignable."""
import os

# Avant tout import de l'application : mode démo de l'authentification (en-tête X-Dev-Role).
os.environ.setdefault("ENVIRONMENT", "development")
os.environ["AUTH_DEV_MODE"] = "true"
# Le TestClient exécute le démarrage de l'API : pas de préchargement Ollama pendant les tests.
os.environ["LLM_WARMUP_ON_STARTUP"] = "false"
# Ni l'indexation en arrière-plan : elle prendrait les tâches que les tests traitent eux-mêmes
# (_process, recover_stale_jobs) et rendrait ces tests aléatoires.
os.environ["RAG_INDEX_WORKER"] = "false"

import uuid  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from typing import Callable, Iterator  # noqa: E402

import psycopg  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.core.security import hash_password  # noqa: E402
from app.db.session import get_connection, get_dict_connection  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import UserAccount  # noqa: E402
from app.services import user_service  # noqa: E402


@pytest.fixture(autouse=True)
def no_query_rewrite(monkeypatch):
    """La reformulation appelle Ollama : désactivée par défaut dans les tests.
    Un test qui veut la vérifier remplace `chat_service.rewrite_search_query` lui-même."""
    from app.services import chat_service

    async def keep_original(*_args, **_kwargs):
        return None

    monkeypatch.setattr(chat_service, "rewrite_search_query", keep_original)


@pytest.fixture(autouse=True)
def no_llm_tool_selection(monkeypatch):
    """Le choix d'outil par le LLM (SA-62) appelle Ollama : désactivé par défaut dans les tests.
    Un test qui veut le vérifier remplace `tool_selection.select_with_llm` lui-même."""
    from app.agents import tool_selection

    async def no_tool(*_args, **_kwargs):
        return None

    monkeypatch.setattr(tool_selection, "select_with_llm", no_tool)


@pytest.fixture(scope="session")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(scope="session")
def db():
    """Connexion directe (préparation / nettoyage). Ignore les tests si la base n'est pas prête."""
    try:
        conn = get_connection()
        ready = conn.execute("SELECT to_regclass('public.payment_plan') IS NOT NULL").fetchone()[0]
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL injoignable : lancer `docker compose up -d`.")
    if not ready:
        pytest.skip("Migration 002 absente : lancer `python -m app.db.migrate` puis `python -m app.db.seed`.")
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def catalog_cleanup(db):
    """Supprime, à la fin de chaque module, tout ce que les tests ont créé (codes « T-… »).
    Ordre : comptes de test (et leurs préinscriptions) d'abord, puis formations, puis matières."""
    yield
    db.execute("DELETE FROM app_user WHERE email LIKE 'test-%@smartcampus.test'")
    db.execute("DELETE FROM program WHERE code LIKE 'T-%'")
    db.execute("DELETE FROM subject WHERE code LIKE 'T-%'")


@pytest.hookimpl(optionalhook=True)
def pytest_html_report_title(report):
    """Titre du rapport HTML (python -m pytest --html=rapport_tests.html --self-contained-html)."""
    report.title = "SmartCampus AI - Tests des API du catalogue"


# --- Fixtures SA-23 : sessions visiteur et comptes (perdues lors d'une fusion, restaurées) ---

TEST_PASSWORD = "SecurePassword123!"


def database_available() -> bool:
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1")
        return True
    except Exception:
        return False


requires_db = pytest.mark.skipif(not database_available(),
                                 reason="PostgreSQL inaccessible (docker compose up db)")


@dataclass
class GuestContext:
    token: str
    session_id: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


@pytest.fixture
def make_guest() -> Iterator[Callable[[], GuestContext]]:
    """Fabrique de sessions visiteur réelles (POST /auth/guest), nettoyées en fin de test."""
    client = TestClient(app, raise_server_exceptions=False)
    created: list[str] = []

    def _make() -> GuestContext:
        response = client.post("/api/v1/auth/guest")
        assert response.status_code == 201, response.text
        body = response.json()
        created.append(body["session_id"])
        return GuestContext(token=body["access_token"], session_id=body["session_id"])

    yield _make

    # Ordre imposé : conversation.guest_session_id est ON DELETE SET NULL, or la table
    # exige un propriétaire (CHECK), donc les conversations doivent partir avant la session.
    with get_connection() as connection:
        for session_id in created:
            connection.execute("DELETE FROM conversation WHERE guest_session_id = %s", (session_id,))
            connection.execute("DELETE FROM guest_session WHERE id = %s", (session_id,))


@pytest.fixture
def guest(make_guest) -> GuestContext:
    return make_guest()


@pytest.fixture
def other_guest(make_guest) -> GuestContext:
    """Seconde session visiteur, pour les tests d'isolation."""
    return make_guest()


def random_email() -> str:
    return f"user-{uuid.uuid4().hex[:10]}@example.com"


@pytest.fixture
def make_account() -> Iterator[Callable[..., UserAccount]]:
    """Fabrique de comptes (tous rôles), supprimés en fin de test.

    L'inscription publique ne crée que des candidats : les comptes staff passent
    directement par user_service.create_account. La cascade PostgreSQL nettoie
    candidate_profile, refresh_token et les conversations rattachées.
    """
    created: list[str] = []

    def _make(role: str, institution_code: str | None = None, email: str | None = None,
              password: str = TEST_PASSWORD) -> UserAccount:
        with get_dict_connection() as connection:
            account = user_service.create_account(
                connection, email=email or random_email(), password_hash=hash_password(password),
                first_name="Staff", last_name=role.title(), role=role,
                institution_code=institution_code,
            )
        created.append(account.id)
        return account

    yield _make

    with get_dict_connection() as connection:
        for account_id in created:
            connection.execute("DELETE FROM app_user WHERE id = %s", (account_id,))


@pytest.fixture
def candidate() -> Iterator[dict]:
    """Compte candidat inscrit et connecté via l'API : {id, email, token, headers}."""
    client = TestClient(app, raise_server_exceptions=False)
    email = random_email()
    registered = client.post("/api/v1/auth/register", json={
        "email": email, "password": TEST_PASSWORD, "full_name": "John Doe"})
    assert registered.status_code == 201, registered.text

    logged = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert logged.status_code == 200, logged.text
    token = logged.json()["access_token"]

    account = {"id": registered.json()["id"], "email": email, "token": token,
               "headers": {"Authorization": f"Bearer {token}"}}
    yield account

    with get_dict_connection() as connection:
        connection.execute("DELETE FROM app_user WHERE id = %s", (account["id"],))
