"""Tests de l'orientation (tâche 2) : informations demandées au candidat, comparaison aux
conditions d'admission publiées, recommandations expliquées, question si le profil est incomplet.

- Règles et comparaison (sans base) : besoin reconnu, réponses lues, formations classées.
- Parcours complet du chat sur la base de démonstration (catalogue réel, sans LLM).
"""
from dataclasses import dataclass, field
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.agents import orientation
from app.agents.tool_selection import (NEED_HANDOVER, NEED_RECOMMEND, NEED_SEARCH, ORIENTATION_TOOL, decide,
                                       detect_need)
from app.agents.tools import CatalogProgram
from app.core.config import Settings
from app.db.session import get_dict_connection
from app.main import app
from app.services import chat_service
from tests.conftest import GuestContext, requires_db

client = TestClient(app, raise_server_exceptions=False)
CHAT = "/api/v1/chat/message"
ALL_SERIES = ["Mathématiques", "Sciences expérimentales", "Technique", "Informatique", "Économie et gestion",
              "Lettres", "Sport"]


# --------------------------------------------------------------------------- besoin

@pytest.mark.parametrize("message", [
    "Que me conseillez-vous ?",
    "Pouvez-vous me conseiller une formation ?",
    "Je ne sais pas quoi faire après mon bac",
    "Quelle formation choisir après une licence ?",
    "J'ai besoin d'orientation",
    "What should I study?",
    "Can you recommend a program for me?",
    "chnowa na9ra ba3d el bac?",
])
def test_recommendation_request_is_recognized(message):
    assert detect_need(message) == NEED_RECOMMEND


def test_counsellor_and_recommendation_letter_are_not_orientation():
    assert detect_need("Je veux parler à un conseiller") == NEED_HANDOVER
    assert detect_need("Je veux parler à un conseiller d'orientation") == NEED_HANDOVER
    assert detect_need("Faut-il une lettre de recommandation ?") != NEED_RECOMMEND
    assert detect_need("Quelles formations proposez-vous ?") == NEED_SEARCH


# --------------------------------------------------------------------------- lecture des réponses

def test_first_message_can_give_the_whole_profile():
    read = orientation.read_answer("J'ai un bac math et j'aime l'informatique, que me conseillez-vous ?", None, {})
    assert read == {"level": "bac", "series": "Mathématiques", "domains": ["Informatique"]}


def test_current_speciality_is_not_the_wanted_field():
    read = orientation.read_answer("J'ai une licence en informatique de gestion", None, {})
    assert read == {"level": "licence", "speciality": "informatique de gestion"}
    # « Je veux faire un master en finance » : un projet (domaine), pas le niveau actuel.
    assert orientation.read_answer("Je veux faire un master en finance", None, {}) == {
        "domains": ["Économie et finance"]}


def test_answers_to_each_question():
    assert orientation.read_answer("terminale", "level", {}) == {"level": "bac"}
    assert orientation.read_answer("Je suis en prépa MP", "level", {}) == {"level": "prepa", "section": "MP"}
    # « éco-gestion » est une section du bac, pas le domaine Gestion.
    assert orientation.read_answer("éco-gestion", "series", {"level": "bac"}) == {"series": "Économie et gestion"}
    assert orientation.read_answer("comptabilité", "speciality", {"level": "licence"}) == {
        "speciality": "comptabilité"}
    assert orientation.read_answer("le génie civil", "domains", {"level": "bac"}) == {"domains": ["Génie civil"]}
    assert orientation.read_answer("devenir développeur web", "goals", {"domains": ["Gestion et commerce"]}) == {
        "goals": "devenir développeur web"}
    assert orientation.is_skip("Je ne sais pas encore") and orientation.is_skip("non merci")
    assert orientation.read_answer("I have a baccalaureate in sport", None, {}) == {"level": "bac", "series": "Sport"}


def test_questions_follow_the_profile():
    assert orientation.next_missing({}) == "level"
    assert orientation.next_missing({"level": "bac"}) == "series"
    assert orientation.next_missing({"level": "prepa"}) == "section"
    assert orientation.next_missing({"level": "master"}) == "speciality"
    assert orientation.next_missing({"level": "bac", "series": "Lettres"}) == "domains"
    assert orientation.next_missing({"level": "bac", "series": "", "domains": []}) == "goals"
    assert orientation.next_missing({"level": "", "domains": ["Droit"], "goals": ""}) is None
    assert "section du bac" in orientation.question("series", {"level": "bac"}, "fr")
    assert "specialty of your master's degree" in orientation.question("speciality", {"level": "master"}, "en")


# --------------------------------------------------------------------------- comparaison (catalogue de test)

@dataclass
class Req:
    kind: str
    description: str
    accepted_bac_series: list | None = None
    required_program_id: UUID | None = None
    min_average: float | None = None
    is_mandatory: bool = True
    category: str = "admission"
    id: UUID = field(default_factory=uuid4)


@dataclass
class Prog:
    code: str
    name: str
    school: str
    cycle: str
    career_outcomes: str = ""
    id: UUID = field(default_factory=uuid4)


PREPA = Prog("PREPA-INT", "Cycle Préparatoire aux Grandes Écoles d'Ingénieurs (MP1 / MP2)", "IIT", "preparatory")
PROGRAMS = [
    Prog("LIC-INFO", "Licence en Informatique", "IIT", "bachelor", "Développeur Web, Data Analyst"),
    Prog("BBI", "Bachelor in Business Intelligence", "ISB", "bachelor"),
    PREPA,
    Prog("ING-INFO", "Cycle Ingénieur en Génie Informatique", "IIT", "engineering",
         "Développeur logiciel, Ingénieur en cybersécurité"),
    Prog("LIC-DA", "Licence Nationale en Droit des Affaires", "ISB", "bachelor",
         "Avocat d'affaires ; Juriste d'entreprise"),
    Prog("MP-COMPTA", "Mastère Professionnel en Comptabilité", "ISB", "master"),
    Prog("MP-FIN", "Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière", "ISB", "master"),
    Prog("LIC-SI", "Licence Nationale en Sciences Infirmières", "2I2S", "bachelor",
         "Infirmier en soins généraux ; santé publique"),
]
BY_CODE = {program.code: program for program in PROGRAMS}
REQUIREMENTS = {
    BY_CODE["LIC-INFO"].id: [Req("bac_series", "Baccalauréat scientifique.",
                                 ["Mathématiques", "Sciences expérimentales", "Informatique",
                                  "Économie et gestion", "Technique"])],
    BY_CODE["BBI"].id: [Req("bac_series", "Baccalauréat (toutes sections).", ALL_SERIES)],
    PREPA.id: [Req("bac_series", "Baccalauréat scientifique.",
                   ["Mathématiques", "Sciences expérimentales", "Informatique", "Technique"])],
    BY_CODE["ING-INFO"].id: [
        Req("prior_diploma", "Diplôme du cycle préparatoire (MP, PC ou PT).", required_program_id=PREPA.id,
            is_mandatory=False, category="prerequisite"),
        Req("prior_diploma", "Ou une Licence dans une spécialité éligible : informatique de gestion, réseaux, "
            "mathématiques appliquées.", is_mandatory=False, category="prerequisite"),
        Req("entrance_exam", "Étude du dossier et entretien de motivation."),
    ],
    BY_CODE["LIC-DA"].id: [Req("bac_series", "Baccalauréat (toutes sections).", ALL_SERIES)],
    BY_CODE["MP-COMPTA"].id: [Req("prior_diploma", "Être titulaire d'une licence en comptabilité.",
                                  category="prerequisite")],
    BY_CODE["MP-FIN"].id: [Req("prior_diploma", "Licence ou master en gestion, finance, comptabilité ou "
                               "économie (ou diplôme équivalent).", category="prerequisite")],
    BY_CODE["LIC-SI"].id: [Req("bac_series", "Baccalauréat Sciences expérimentales, Mathématiques, Sport ou Lettres.",
                               ["Sciences expérimentales", "Mathématiques", "Sport", "Lettres"])],
}


def _assess(profile: dict, language: str = "fr"):
    offers = orientation.build_offers(PROGRAMS, REQUIREMENTS)
    return orientation.assess(profile, offers, language)


def _codes(verdicts) -> list[str]:
    return [verdict.offer.code for verdict in verdicts]


def test_programs_get_their_field_from_their_name():
    offers = {offer.code: offer for offer in orientation.build_offers(PROGRAMS, REQUIREMENTS)}
    assert offers["BBI"].domains == {"Gestion et commerce", "Informatique"}
    # « Ingénierie financière » n'en fait pas une école d'ingénieurs.
    assert offers["MP-FIN"].domains == {"Économie et finance", "Gestion et commerce"}
    # La prépa mène aux cycles ingénieurs qui la demandent : elle hérite de leur domaine.
    assert offers["PREPA-INT"].leads_to == [offers["ING-INFO"]]
    assert "Informatique" in offers["PREPA-INT"].inherited


def test_bac_maths_in_computer_science():
    result = _assess({"level": "bac", "series": "Mathématiques", "domains": ["Informatique"], "goals": ""})
    assert _codes(result.recommended) == ["LIC-INFO", "BBI", "PREPA-INT"]
    assert all(verdict.status == "ok" for verdict in result.recommended)
    assert _codes(result.excluded) == ["ING-INFO"]
    assert "accessible après le cycle préparatoire ou une licence" in result.excluded[0].reasons[0]
    reply = orientation.render({"level": "bac", "series": "Mathématiques", "domains": ["Informatique"]},
                               result, "fr")
    assert "1. Licence en Informatique (IIT)" in reply
    assert "Votre bac Mathématiques fait partie des sections acceptées." in reply
    assert "prépare l'accès aux cycles ingénieurs, dont Cycle Ingénieur en Génie Informatique" in reply
    assert "L'admission est décidée par l'école" in reply


def test_bac_section_not_accepted_is_explained():
    result = _assess({"level": "bac", "series": "Lettres", "domains": ["Informatique"], "goals": ""})
    assert _codes(result.recommended) == ["BBI"]
    reasons = {verdict.offer.code: verdict.reasons[0] for verdict in result.excluded}
    assert reasons["LIC-INFO"].startswith("réservée aux bacs Mathématiques")
    assert "PREPA-INT" in reasons and "ING-INFO" in reasons


def test_licence_speciality_is_compared_to_the_published_list():
    result = _assess({"level": "licence", "speciality": "comptabilité", "domains": ["Économie et finance"],
                      "goals": ""})
    assert set(_codes(result.recommended)) == {"MP-COMPTA", "MP-FIN"}
    assert all(verdict.status == "ok" for verdict in result.recommended)
    other = _assess({"level": "licence", "speciality": "droit privé", "domains": ["Économie et finance"],
                     "goals": ""})
    compta = next(v for v in other.recommended if v.offer.code == "MP-COMPTA")
    assert compta.status == "check" and "n'apparaît pas" in compta.reasons[0]
    engineering = _assess({"level": "licence", "speciality": "informatique de gestion",
                           "domains": ["Informatique"], "goals": ""})
    assert engineering.recommended[0].offer.code == "ING-INFO"
    assert engineering.recommended[0].status == "ok"


def test_prepa_section_and_goal():
    result = _assess({"level": "prepa", "section": "BG", "domains": ["Informatique"], "goals": ""})
    reasons = {verdict.offer.code: verdict.reasons[0] for verdict in result.excluded}
    assert result.recommended == []
    assert reasons["ING-INFO"] == "réservée aux sections MP, PC ou PT"
    assert reasons["LIC-INFO"] == "formation qui commence plus tôt que votre niveau actuel"
    goal = _assess({"level": "bac", "series": "Mathématiques", "domains": ["Informatique"],
                    "goals": "devenir développeur"})
    assert goal.recommended[0].offer.code == "LIC-INFO"
    assert goal.recommended[0].goal_quote == "Développeur Web"
    # Le débouché cité est celui qui reprend le plus de mots de l'objectif.
    finance = orientation.Offer(uuid4(), "MP-FIN", "Finance", "ISB", "master",
                                "Prepares graduates for roles across corporate finance: Treasurer ; "
                                "Financial Analyst / Credit Analyst (Analyste financier)", [])
    assert orientation._goal_quote({"analyste", "financier"}, finance) == "Financial Analyst"


def test_without_field_the_open_programs_are_listed():
    profile = {"level": "bac", "series": "Sciences expérimentales", "domains": [], "goals": ""}
    reply = orientation.render(profile, _assess(profile), "fr")
    assert "Formations ouvertes à votre profil" in reply
    assert "Licence Nationale en Sciences Infirmières (2I2S)" in reply
    assert "que me conseillez-vous en informatique" in reply


def test_english_reply():
    profile = {"level": "bac", "series": "Sport", "domains": ["Santé"], "goals": "become a nurse"}
    reply = orientation.render(profile, _assess(profile, "en"), "en")
    assert "Here are the programs I recommend" in reply
    assert "Your baccalaureate section (Sport) is accepted." in reply
    assert "Admission is decided by the school" in reply


# --------------------------------------------------------------------------- choix de l'outil

CATALOG = [CatalogProgram(UUID(int=1), "LIC-INFO", "Licence en Informatique", "IIT")]


def test_orientation_continues_until_another_question():
    state = {"orientation_workflow_active": True}
    assert decide("Que me conseillez-vous ?", None, [], CATALOG).call.name == ORIENTATION_TOOL
    for answer in ("Mathématiques", "je ne sais pas", "Je veux travailler dans les métiers de la data"):
        assert decide(answer, None, [], CATALOG, "guest", state).call.name == ORIENTATION_TOOL
    other = decide("Quels sont les frais de la licence en informatique ?", None, [], CATALOG, "guest", state)
    assert other.call.name == "frais_scolarite"
    # Une reformulation du LLM qui parle d'orientation ne démarre pas le parcours.
    assert decide("bonjour", "orientation après le bac", [], CATALOG).call.name == "rechercher_formations"


# --------------------------------------------------------------------------- parcours complet du chat

@pytest.fixture
def no_llm(monkeypatch) -> list:
    calls = []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Réponse test."

    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    monkeypatch.setattr(chat_service, "get_settings", lambda: Settings(rag_enabled=False))
    return calls


def _say(headers: dict, message: str, session_id: str | None = None) -> dict:
    body = {"message": message} | ({"session_id": session_id} if session_id else {})
    response = client.post(CHAT, headers=headers, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _draft(session_id: str) -> dict:
    with get_dict_connection() as conn:
        return conn.execute("SELECT profile_draft FROM conversation WHERE id = %s",
                            (session_id,)).fetchone()["profile_draft"] or {}


@requires_db
def test_chat_asks_the_missing_information_then_recommends(guest: GuestContext, no_llm):
    first = _say(guest.headers, "Que me conseillez-vous ?")
    session = first["session_id"]
    assert first["tools_used"] == [ORIENTATION_TOOL] and first["next_action"] == "ask_question"
    assert "Quel est votre niveau d'études actuel" in first["reply"]

    second = _say(guest.headers, "bac math", session)
    assert "C'est noté : bac Mathématiques." in second["reply"]
    assert "Quel domaine vous attire le plus" in second["reply"]

    third = _say(guest.headers, "l'informatique", session)
    assert "objectif professionnel" in third["reply"]

    final = _say(guest.headers, "je ne sais pas", session)
    assert final["next_action"] == "explain_program" and final["sources"] == []
    assert "Voici les formations que je vous recommande" in final["reply"]
    assert "Licence en Informatique (IIT)" in final["reply"]
    assert "Cycle Ingénieur en Génie Informatique (IIT) : accessible après" in final["reply"]
    assert "L'admission est décidée par l'école" in final["reply"]
    assert no_llm == []  # tout est écrit par le Backend
    draft = _draft(session)
    assert "orientation_workflow_active" not in draft
    assert draft["agent_orientation"]["series"] == "Mathématiques"


@requires_db
def test_chat_recommends_at_once_when_the_profile_is_complete(guest: GuestContext, no_llm):
    body = _say(guest.headers, "J'ai un bac sciences expérimentales et je veux devenir infirmière : "
                               "que me conseillez-vous ?")
    assert body["next_action"] == "explain_program"
    assert "1. Licence Nationale en Sciences Infirmières (2I2S)" in body["reply"]
    assert "Objectif : débouché publié" in body["reply"]


@requires_db
def test_another_question_is_answered_then_orientation_resumes(guest: GuestContext, no_llm):
    session = _say(guest.headers, "Que me conseillez-vous ?")["session_id"]
    side = _say(guest.headers, "Quels sont les frais du génie informatique ?", session)
    assert side["tools_used"] == ["frais_scolarite"] and len(no_llm) == 1
    assert side["reply"].endswith("Pour continuer votre orientation : Quel est votre niveau d'études actuel : "
                                  "baccalauréat (ou terminale), cycle préparatoire, licence, master ou cycle "
                                  "ingénieur ?")
    assert "niveau : " not in side["reply"]
    resumed = _say(guest.headers, "Je suis en terminale", session)
    assert "Quelle est votre section du bac" in resumed["reply"]

    cancelled = _say(guest.headers, "annuler", session)
    assert "annulé" in cancelled["reply"]
    assert "agent_orientation" not in _draft(session)


@requires_db
def test_candidate_recommendations_are_saved_for_the_school(candidate: dict, no_llm):
    message = "J'ai un bac math, j'aime l'informatique, je veux devenir développeur : que me conseillez-vous ?"
    _say(candidate["headers"], message)
    _say(candidate["headers"], message)
    with get_dict_connection() as conn:
        rows = conn.execute(
            "SELECT p.code, r.rank, r.status, r.origin, r.score, r.justification FROM recommendation r "
            "JOIN program p ON p.id = r.program_id WHERE r.candidate_id = %s ORDER BY r.created_at, r.rank",
            (candidate["id"],)).fetchall()
    proposed = [row for row in rows if row["status"] == "proposed"]
    assert [row["code"] for row in proposed][0] == "LIC-INFO"
    assert {row["origin"] for row in rows} == {"ai"}
    assert len(rows) == 2 * len(proposed)  # la 2e demande remplace la 1re (« superseded »)
    assert "sections acceptées" in proposed[0]["justification"]
    assert 0 < proposed[0]["score"] <= 100


@requires_db
def test_orientation_can_be_turned_off(guest: GuestContext, no_llm):
    with get_dict_connection() as conn:
        saved = conn.execute("SELECT * FROM agent_setting WHERE institution_id IS NULL").fetchone()
        conn.execute(
            "INSERT INTO agent_setting (institution_id, disabled_tools) VALUES (NULL, %s) "
            "ON CONFLICT ((institution_id IS NULL)) WHERE institution_id IS NULL "
            "DO UPDATE SET disabled_tools = EXCLUDED.disabled_tools", ([ORIENTATION_TOOL],))
    try:
        body = _say(guest.headers, "Que me conseillez-vous ?")
        assert "recommandations personnalisées ne sont pas disponibles" in body["reply"]
        assert "orientation_workflow_active" not in _draft(body["session_id"])
    finally:
        with get_dict_connection() as conn:
            if saved:
                conn.execute("UPDATE agent_setting SET disabled_tools = %s WHERE institution_id IS NULL",
                             (saved["disabled_tools"],))
            else:
                conn.execute("DELETE FROM agent_setting WHERE institution_id IS NULL")
