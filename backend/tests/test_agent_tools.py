"""Tests SA-62 : identification du besoin, sélection et appel des outils de l'agent.

- Règles (sans base ni Ollama) : besoin reconnu en français, anglais, tunisien et
  arabizi ; formation reconnue dans le message ou dans l'historique.
- Choix par le LLM : son JSON est vérifié avant toute exécution.
- Outils réels sur la base de démonstration (seed.sql) et parcours complet du chat.
"""
import asyncio
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.agents import glossary, tool_selection, tools
from app.agents.tool_selection import (NEED_ADMISSION, NEED_COMPARE, NEED_CURRICULUM, NEED_DETAILS,
                                       NEED_APPOINTMENT, NEED_FEES, NEED_HANDOVER,
                                       NEED_PREREGISTRATION, NEED_SEARCH, decide,
                                       detect_need, match_programs, parse_selection, worth_asking_llm)
from app.agents.tool_selection import select_with_llm as real_select_with_llm
from app.agents.tools import CatalogProgram, ToolCall, ToolContext
from app.core.config import Settings
from app.db.session import get_dict_connection
from app.main import app
from app.services import chat_service, llm_service, tool_agent_service
from tests.conftest import GuestContext, requires_db

client = TestClient(app, raise_server_exceptions=False)

ING_INFO = CatalogProgram(UUID(int=1), "ING-INFO", "Cycle ingénieur en génie informatique", "IIT")
PREPA = CatalogProgram(UUID(int=2), "PREPA-INT", "Cycle préparatoire intégré", "IIT")
LIC_GEST = CatalogProgram(UUID(int=3), "LIC-GEST", "Licence en sciences de gestion", "ISB")
MP_FIN = CatalogProgram(UUID(int=4), "MP-FIN", "Master professionnel en finance", "ISB")
CATALOG = [ING_INFO, PREPA, LIC_GEST, MP_FIN]


# --------------------------------------------------------------------------- besoin

@pytest.mark.parametrize("message, need", [
    ("Quels sont les frais du génie informatique ?", NEED_FEES),
    ("How much does the master in finance cost?", NEED_FEES),
    ("9adech yetkallef el master finance?", NEED_FEES),
    ("9adeh yetkalef el cycle ingenieur informatique fi IIT?", NEED_FEES),
    ("salam, b9adeh el 9raya fi ISA?", NEED_FEES),
    ("قداش معاليم الماستر؟", NEED_FEES),
    ("Quels sont les frais d'inscription ?", NEED_FEES),
    ("Quelles sont les conditions d'admission ?", NEED_ADMISSION),
    ("chneya les chourout bech nod5ol?", NEED_ADMISSION),
    ("Quelles matières en première année ?", NEED_CURRICULUM),
    ("Je veux m'inscrire en licence", NEED_PREREGISTRATION),
    ("Quels sont les débouchés de cette formation ?", NEED_DETAILS),
    ("Quelles formations proposez-vous ?", NEED_SEARCH),
    ("Je veux étudier l'informatique", NEED_SEARCH),
    ("Je veux parler à un conseiller", NEED_HANDOVER),
    ("Je veux prendre un rendez-vous", NEED_APPOINTMENT),
    ("n7eb nahki m3a insan", NEED_HANDOVER),
    ("Quelle différence entre la prépa et la licence ?", NEED_COMPARE),
])
def test_need_is_detected_in_every_language(message, need):
    assert detect_need(message) == need


def test_no_need_for_a_greeting():
    assert detect_need("Bonjour") is None
    assert not worth_asking_llm("Bonjour")
    assert not worth_asking_llm("aslema ya3tik saha")
    assert worth_asking_llm("Je ne sais pas quoi faire après mon bac")


# --------------------------------------------------------------------------- formation

def test_program_is_matched_by_name_school_alias_and_code():
    assert match_programs(["9adech el master finance fel ISB"], CATALOG) == [MP_FIN]
    assert match_programs(["Quels sont les frais du génie informatique à l'IIT ?"], CATALOG) == [ING_INFO]
    assert match_programs(["c'est combien la prépa ?"], CATALOG) == [PREPA]
    assert match_programs(["Infos sur ING-INFO"], CATALOG)[0] == ING_INFO


def test_architecture_names_the_isa_architect_degree():
    """« architecture » doit trouver le « Diplôme National d'Architecte » : sans cela, aucune
    règle ne s'applique et la réponse se passe des données officielles du catalogue."""
    dna = CatalogProgram(UUID(int=5), "DNA-ARCH", "Diplôme National d'Architecte", "ISA")
    catalog = [*CATALOG, dna]
    assert match_programs(["Parle-moi de l'architecture à l'ISA"], catalog) == [dna]
    assert match_programs(["Combien coûtent les études d'architecte ?"], catalog) == [dna]
    decision = decide("Parle-moi de l'architecture à l'ISA", None, [], catalog)
    assert decision.call == ToolCall("fiche_formation", {"program_id": str(dna.id)})
    fees = decide("Quels sont les frais de l'architecture ?", None, [], catalog)
    assert fees.call == ToolCall("frais_scolarite", {"program_id": str(dna.id)})


def test_program_of_another_school_or_unknown_is_not_matched():
    assert match_programs(["L'informatique à l'ISB"], CATALOG) == []
    assert match_programs(["Le génie civil"], CATALOG) == []


# --------------------------------------------------------------------------- décision par règles

def test_fees_question_calls_the_tuition_tool():
    decision = decide("Quels sont les frais du génie informatique ?", None, [], CATALOG)
    assert decision.call == ToolCall("frais_scolarite", {"program_id": str(ING_INFO.id)})


def test_followup_takes_the_program_from_the_history():
    history = [
        {"role": "user", "content": "Parle-moi du master en finance"},
        {"role": "assistant", "content": "C'est un master de deux ans."},
        {"role": "user", "content": "et les frais ?"},
    ]
    decision = decide("et les frais ?", None, history, CATALOG)
    assert decision.call == ToolCall("frais_scolarite", {"program_id": str(MP_FIN.id)})


def test_rewritten_query_is_used_to_find_the_program():
    decision = decide("w el frais mte3ha?", "Quels sont les frais du master en finance ?", [], CATALOG)
    assert decision.call.name == "frais_scolarite"
    assert decision.call.arguments == {"program_id": str(MP_FIN.id)}


def test_question_without_program_asks_which_one():
    decision = decide("Quelles sont les conditions ?", None, [], CATALOG)
    assert decision.call is None
    assert decision.next_action == "ask_question"
    assert "which program" in decision.hint


def test_school_with_a_single_program_names_that_program():
    dna = CatalogProgram(UUID(int=5), "DNA-ARCH", "Diplôme National d'Architecte", "ISA")
    catalog = [*CATALOG, dna]
    fees = decide("Quels sont les frais à l'ISA ?", None, [], catalog)
    assert fees.call == ToolCall("frais_scolarite", {"program_id": str(dna.id)})
    # L'IIT a plusieurs formations : on demande toujours laquelle.
    assert decide("Quels sont les frais à l'IIT ?", None, [], catalog).call is None


def test_program_question_lists_the_programs_of_the_school_or_the_schools():
    catalog = [CatalogProgram(p.id, p.code, p.name, p.school,
                              "Institut International de Technologie" if p.school == "IIT"
                              else "International School of Business") for p in CATALOG]
    at_isb = tool_agent_service.program_question(NEED_ADMISSION, ["ISB"], catalog, "fr")
    assert at_isb.startswith("Les conditions d'admission dépendent de la formation : laquelle vous intéresse ?")
    assert "- Licence en sciences de gestion" in at_isb and "- Master professionnel en finance" in at_isb
    assert "génie informatique" not in at_isb

    anywhere = tool_agent_service.program_question(NEED_FEES, [], catalog, "en")
    assert anywhere.startswith("Tuition fees depend on the program: which program are you interested in, "
                               "and at which school?")
    assert "- IIT (Institut International de Technologie)" in anywhere
    assert "- ISB (International School of Business)" in anywhere


def test_two_programs_are_compared():
    decision = decide("Comparer la licence en gestion et le master finance", None, [], CATALOG)
    assert decision.call.name == "comparer_formations"
    assert set(decision.call.arguments["program_ids"]) == {str(LIC_GEST.id), str(MP_FIN.id)}


def test_preregistration_gives_conditions_and_next_action():
    decision = decide("Je veux m'inscrire au master en finance", None, [], CATALOG)
    assert decision.call == ToolCall("conditions_admission", {"program_id": str(MP_FIN.id)})
    assert decision.next_action == "start_preregistration"


def test_candidate_preregistration_and_appointment_use_workflow_tools():
    preregistration = decide(
        "Je veux m'inscrire en informatique", None, [], CATALOG, "candidate",
    )
    assert preregistration.call == ToolCall("preparer_preinscription")
    appointment = decide(
        "Je veux prendre un rendez-vous", None, [], CATALOG, "candidate",
    )
    assert appointment.call == ToolCall("lister_creneaux")
    followup = decide(
        "le premier", None, [], CATALOG, "candidate", {"appointment_workflow_active": True},
    )
    assert followup.call == ToolCall("preparer_rendezvous")


def test_search_uses_the_student_interest_and_school():
    decision = decide("Je veux étudier l'informatique à l'IIT", None, [], CATALOG)
    assert decision.call == ToolCall("rechercher_formations", {"query": "informatique", "school": "IIT"})


def test_handover_and_greeting():
    assert decide("Je veux parler à un conseiller", None, [], CATALOG).call.name == "relais_humain"
    assert decide("Bonjour", None, [], CATALOG).call is None


# --------------------------------------------------------------------------- choix par le LLM

def test_llm_choice_is_checked_before_use():
    assert parse_selection('{"tool": "frais_scolarite", "program_code": "mp-fin"}', CATALOG) == \
        ToolCall("frais_scolarite", {"program_id": str(MP_FIN.id)}, "llm")
    assert parse_selection('Voici : {"tool": "relais_humain"}', CATALOG) == ToolCall("relais_humain", {}, "llm")
    assert parse_selection('{"tool": "none"}', CATALOG) is None
    assert parse_selection('{"tool": "supprimer_base"}', CATALOG) is None          # outil inconnu
    assert parse_selection('{"tool": "frais_scolarite", "program_code": "XX"}', CATALOG) is None
    assert parse_selection('{"tool": "comparer_formations", "program_codes": ["MP-FIN"]}', CATALOG) is None
    assert parse_selection("je ne sais pas", CATALOG) is None


def test_school_name_given_as_search_keyword_becomes_the_school_filter():
    assert parse_selection('{"tool": "rechercher_formations", "query": "IIT", "school": null}', CATALOG) == \
        ToolCall("rechercher_formations", {"query": None, "school": "IIT"}, "llm")
    assert parse_selection('{"tool": "rechercher_formations", "query": "finance", "school": "isb"}',
                           CATALOG) == ToolCall("rechercher_formations", {"query": "finance", "school": "ISB"}, "llm")


def test_off_topic_search_chosen_by_the_llm_is_set_aside():
    listing = tools.ToolResult("rechercher_formations", "catalog",
                               "Formations trouvées dans le catalogue officiel (4) :", "ask_question")
    no_match = tools.ToolResult("rechercher_formations", "catalog",
                                f"{tools.NO_MATCHING_PROGRAM} à « transport ».", "ask_question")
    by_llm = lambda **args: ToolCall("rechercher_formations", {"query": None, "school": None, **args}, "llm")
    by_rules = ToolCall("rechercher_formations", {"query": None, "school": "ISB"}, "rules")

    # « fama transport mel IIT … ? » : liste générale ou sujet sans formation -> écartée.
    assert tool_agent_service.off_topic_search(by_llm(school="IIT"), listing)
    assert tool_agent_service.off_topic_search(by_llm(query="transport"), no_match)
    # Une vraie recherche du modèle, ou un choix des règles (besoin reconnu), est gardée.
    assert not tool_agent_service.off_topic_search(by_llm(query="finance"), listing)
    assert not tool_agent_service.off_topic_search(by_rules, listing)
    fees = ToolCall("frais_scolarite", {"program_id": str(MP_FIN.id)}, "llm")
    assert not tool_agent_service.off_topic_search(fees, listing)


def test_llm_selection_sends_tools_and_catalog(monkeypatch):
    seen = {}

    async def fake_generate_reply(messages, **kwargs):
        seen["prompt"], seen["kwargs"] = messages[0]["content"], kwargs
        return '{"tool": "fiche_formation", "program_code": "PREPA-INT"}'

    monkeypatch.setattr(llm_service, "generate_reply", fake_generate_reply)
    call = asyncio.run(real_select_with_llm("Je sais pas quoi faire après le bac", CATALOG, settings=Settings()))
    assert call == ToolCall("fiche_formation", {"program_id": str(PREPA.id)}, "llm")
    assert "frais_scolarite" in seen["prompt"] and "PREPA-INT" in seen["prompt"]
    assert seen["kwargs"]["temperature"] == 0


# --------------------------------------------------------------------------- outils réels (base de démo)

def _real_program(code: str) -> CatalogProgram:
    with get_dict_connection() as conn:
        catalog = tool_agent_service.load_catalog(conn)
    return next(program for program in catalog if program.code == code)


def _run(call: ToolCall) -> tools.ToolResult:
    with get_dict_connection() as conn:
        return tools.execute(call, conn, ToolContext(conversation_id=None, message="test"))


@requires_db
def test_tuition_tool_returns_official_amounts():
    result = _run(ToolCall("frais_scolarite", {"program_id": str(_real_program("ING-INFO").id)}))
    assert result.next_action == "explain_program"
    assert "Frais de scolarité (2026-2027, année d'étude 1) : 778 TND" in result.text
    assert "234 EUR" in result.text and "Frais d'inscription (2026-2027) : 800 TND" in result.text


@requires_db
def test_admission_curriculum_and_sheet_tools():
    program_id = str(_real_program("ING-INFO").id)
    assert "Conditions officielles" in _run(ToolCall("conditions_admission", {"program_id": program_id})).text
    assert "Année 1" in _run(ToolCall("programme_etudes", {"program_id": program_id})).text
    sheet = _run(ToolCall("fiche_formation", {"program_id": program_id})).text
    assert "Cycle Ingénieur en Génie Informatique" in sheet and "IIT" in sheet


@requires_db
def test_search_tool_falls_back_to_the_whole_catalog():
    found = _run(ToolCall("rechercher_formations", {"query": "informatique", "school": None})).text
    assert "ING-INFO" in found
    assert "ING-GC" in _run(ToolCall("rechercher_formations", {"query": "civil", "school": None})).text
    fallback = _run(ToolCall("rechercher_formations", {"query": "astronomie", "school": None})).text
    assert "Aucune formation du catalogue ne correspond à « astronomie »" in fallback
    assert "MP-FIN" in fallback and "ING-INFO" in fallback  # tout le catalogue, une ligne chacune


@requires_db
def test_search_by_school_lists_every_program():
    with get_dict_connection() as conn:
        catalog = tool_agent_service.load_catalog(conn)
    isb = [program.code for program in catalog if program.school == "ISB"]
    assert len(isb) > tools.MAX_LISTED_PROGRAMS  # sinon le test ne prouve rien
    listing = _run(ToolCall("rechercher_formations", {"query": None, "school": "ISB"})).text
    assert all(f"(code {code})" in listing for code in isb)
    assert "Liste partielle" not in listing and "résultat raccourci" not in listing
    everything = _run(ToolCall("rechercher_formations", {"query": None, "school": None})).text
    assert all(f"(code {program.code})" in everything for program in catalog)
    assert "résultat raccourci" not in everything


@requires_db
def test_unpublished_tuition_is_stated_explicitly():
    # ISA : seuls les frais d'inscription sont publiés, pas les frais de scolarité.
    architecture = _run(ToolCall("frais_scolarite", {"program_id": str(_real_program("DNA-ARCH").id)})).text
    assert "Frais d'inscription (2026-2027) : 800 TND" in architecture
    assert tools.TUITION_NOT_PUBLISHED in architecture
    sheet = _run(ToolCall("fiche_formation", {"program_id": str(_real_program("DNA-ARCH").id)})).text
    assert tools.TUITION_NOT_PUBLISHED in sheet
    engineering = _run(ToolCall("frais_scolarite", {"program_id": str(_real_program("ING-INFO").id)})).text
    assert "NON PUBLIÉS" not in engineering


@requires_db
def test_no_published_fees_is_answered_by_the_backend(guest: GuestContext, monkeypatch):
    # 2I2S ne publie aucun frais : le Backend répond lui-même, le modèle n'a rien à compléter.
    nursing = _real_program("LIC-SI")
    result = _run(ToolCall("frais_scolarite", {"program_id": str(nursing.id)}))
    assert result.reply == tools.no_fees_reply(nursing.name, "2I2S", "fr")
    # Des frais publiés (même seulement d'inscription) restent expliqués par le modèle.
    assert _run(ToolCall("frais_scolarite", {"program_id": str(_real_program("DNA-ARCH").id)})).reply is None

    calls = _capture_llm(monkeypatch)
    body = client.post("/api/v1/chat/message", headers=guest.headers,
                       json={"message": "Quels sont les frais de la licence en sciences infirmières ?"}).json()
    assert body["tools_used"] == ["frais_scolarite"] and calls == []
    assert body["reply"].startswith(f"Aucun frais n'est publié pour « {nursing.name} » (2I2S)")


@requires_db
def test_compare_tool_lists_both_programs():
    ids = [str(_real_program("LIC-GEST").id), str(_real_program("MP-FIN").id)]
    result = _run(ToolCall("comparer_formations", {"program_ids": ids}))
    assert result.next_action == "compare_programs"
    assert "Licence Nationale en Gestion" in result.text and "Finance d'Entreprise" in result.text


def test_unknown_tool_is_refused():
    with pytest.raises(tools.ToolError):
        tools.execute(ToolCall("supprimer_base"), conn=None, context=ToolContext(None, "x"))


# --------------------------------------------------------------------------- parcours complet du chat

def _capture_llm(monkeypatch, settings: Settings | None = None) -> list:
    calls = []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Réponse test."

    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    monkeypatch.setattr(chat_service, "get_settings", lambda: settings or Settings(rag_enabled=False))
    return calls


@requires_db
def test_chat_calls_the_tuition_tool_and_traces_it(guest: GuestContext, monkeypatch):
    calls = _capture_llm(monkeypatch)
    response = client.post("/api/v1/chat/message", headers=guest.headers,
                           json={"message": "Quels sont les frais du génie informatique à l'IIT ?"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["tools_used"] == ["frais_scolarite"]
    assert body["next_action"] == "explain_program"
    assert body["sources"] == []  # les sources restent celles du RAG
    system_prompt = calls[0][0]["content"]
    assert '<tool_result name="frais_scolarite">' in system_prompt
    assert "778 TND" in system_prompt
    with get_dict_connection() as conn:
        run = conn.execute("SELECT status, tool_calls FROM agent_run WHERE conversation_id = %s",
                           (body["session_id"],)).fetchone()
        message = conn.execute("SELECT next_action, agent_run_id FROM message WHERE conversation_id = %s "
                               "AND role = 'assistant'", (body["session_id"],)).fetchone()
    assert run["status"] == "success" and run["tool_calls"][0]["tool"] == "frais_scolarite"
    assert message["next_action"] == "explain_program" and message["agent_run_id"] is not None


@requires_db
def test_chat_opens_one_handover_per_conversation(guest: GuestContext, monkeypatch):
    _capture_llm(monkeypatch)
    first = client.post("/api/v1/chat/message", headers=guest.headers,
                        json={"message": "Je veux parler à un conseiller"}).json()
    assert first["pending_action"]["tool"] == "relais_humain"  # SA-63 : confirmation d'abord
    confirmed = client.post("/api/v1/chat/message", headers=guest.headers,
                            json={"session_id": first["session_id"], "message": "oui"}).json()
    assert confirmed["next_action"] == "handover_human"
    assert confirmed["tools_used"] == ["relais_humain"]
    client.post("/api/v1/chat/message", headers=guest.headers,
                json={"session_id": first["session_id"], "message": "Je veux parler à un conseiller"})
    with get_dict_connection() as conn:
        rows = conn.execute("SELECT reason, status FROM handover WHERE conversation_id = %s",
                            (first["session_id"],)).fetchall()
    assert rows == [{"reason": "user_request", "status": "open"}]


@requires_db
def test_chat_uses_the_llm_choice_when_rules_find_nothing(guest: GuestContext, monkeypatch):
    calls = _capture_llm(monkeypatch)
    prepa = _real_program("PREPA-INT")

    async def choose(message, catalog, *, settings, excluded=frozenset()):
        assert prepa in catalog
        return ToolCall("fiche_formation", {"program_id": str(prepa.id)}, "llm")

    monkeypatch.setattr(tool_selection, "select_with_llm", choose)
    body = client.post("/api/v1/chat/message", headers=guest.headers,
                       json={"message": "C'est quoi le mieux pour moi après le lycée ?"}).json()
    assert body["tools_used"] == ["fiche_formation"]
    assert "Cycle Préparatoire aux Grandes Écoles" in calls[0][0]["content"]


@pytest.mark.parametrize("message, is_list", [
    ("Quelles formations propose l'ISB ?", True),
    ("Quelles sont vos formations ?", True),
    ("Liste des formations de l'IIT", True),
    ("What programs do you offer?", True),
    ("Est-ce que vous avez des formations en informatique ?", True),
    ("Je veux étudier l'informatique", False),
    ("Je veux étudier l'informatique, c'est possible avec un bac lettres ?", False),
    ("chnowa les formations eli 3andkom fi ISB?", True),
    ("3andkom formation fi astronomie?", True),
    ("شنوة التكوينات اللي عندكم في ISB؟", True),
    ("9adeh yetkalef el cycle ingenieur informatique fi IIT?", False),
    ("شنوة الشروط باش ندخل الإجازة في الإعلامية؟", False),
])
def test_list_requests_are_recognized(message, is_list):
    assert tool_selection.asks_for_list(message) is is_list


def test_glossary_gives_the_tunisian_meaning():
    # Sens tunisien : la licence (pas un congé), l'informatique (pas la communication).
    assert glossary.gloss("شنوة الشروط باش ندخل الإجازة في الإعلامية؟").split() == [
        "conditions", "d'admission", "licence", "informatique"]
    assert "sciences infirmières" in glossary.gloss("قداش معاليم الإجازة في التمريض في 2I2S؟")
    assert glossary.gloss("ma3alim el ijaza fi 3lamia") == "frais de scolarité licence informatique"
    # « اختصاص » contient « خاص », « الإجمالي » contient « مالي » : aucun contresens.
    assert glossary.gloss("المبلغ الإجمالي") == ""
    assert glossary.gloss("Quels sont les frais ?") == ""
    hint = glossary.rewrite_hint("قداش تكلف القراية في الهندسة الإعلامية في IIT؟")
    assert "الاعلامية = informatique" in hint and "الهندسة = génie" in hint
    assert glossary.rewrite_hint("Bonjour") == ""


LIC_INFO = CatalogProgram(UUID(int=5), "LIC-INFO", "Licence en Informatique", "IIT")
LIC_SI = CatalogProgram(UUID(int=6), "LIC-SI", "Licence Nationale en Sciences Infirmières", "2I2S")
TUNISIAN_CATALOG = [*CATALOG, LIC_INFO, LIC_SI]


@pytest.mark.parametrize("message, bad_rewrite, tool, program", [
    # Reformulations réellement produites par mistral : le glossaire retrouve quand même la formation.
    ("قداش تكلف القراية في الهندسة الإعلامية في IIT؟",
     "Quels sont les frais de scolarité pour l'ingénierie des communications à l'IIT ?", "frais_scolarite", ING_INFO),
    ("شنوة الشروط باش ندخل الإجازة في الإعلامية؟",
     "Quels sont les conditions d'admission à l'obtention de la permission d'absence ?",
     "conditions_admission", LIC_INFO),
    ("قداش معاليم الإجازة في التمريض في 2I2S؟",
     "Quels sont les règles d'absence pour la pratique de l'anesthésie dans le 2I2S ?", "frais_scolarite", LIC_SI),
])
def test_tunisian_arabic_finds_the_program_despite_a_wrong_rewrite(message, bad_rewrite, tool, program):
    decision = decide(message, bad_rewrite, [], TUNISIAN_CATALOG)
    assert decision.call == ToolCall(tool, {"program_id": str(program.id)})


@pytest.mark.parametrize("message, query, school, answered", [
    ("Est-ce que l'IIT propose une formation en médecine ?", "médecine", "IIT", True),
    ("Do you have an astronomy program?", "astronomy", None, True),
    ("3andkom formation fi astronomie?", "astronomie", None, True),
    ("chnowa les formations eli 3andkom fi ISB?", None, "ISB", True),
    ("Est-ce que l'IIT propose des formations en informatique ?", "informatique", "IIT", True),
    ("Quelles formations proposez-vous en anglais ?", None, None, False),
    ("Quelles formations proposez-vous après le bac ?", None, None, False),
])
def test_list_request_topic(message, query, school, answered):
    decision = decide(message, None, [], TUNISIAN_CATALOG)
    assert decision.call.name == "rechercher_formations"
    assert decision.call.arguments == {"query": query, "school": school}
    assert tool_selection.answered_by_list(message, decision.call.arguments, TUNISIAN_CATALOG) is answered


def test_school_alone_does_not_answer_a_question_about_a_field():
    # Sans sujet reconnu, la liste de l'école ne répond pas à « … une formation en X ? ».
    message = "Est-ce que l'IIT propose une formation pour devenir pilote ?"
    assert tool_selection.asks_for_list(message)
    assert not tool_selection.answered_by_list(message, {"query": None, "school": "IIT"}, TUNISIAN_CATALOG)


@requires_db
def test_program_list_is_written_by_the_backend(guest: GuestContext, other_guest: GuestContext, monkeypatch):
    calls = _capture_llm(monkeypatch)
    body = client.post("/api/v1/chat/message", headers=guest.headers,
                       json={"message": "Quelles formations propose l'ISB ?"}).json()
    assert body["tools_used"] == ["rechercher_formations"] and calls == []
    with get_dict_connection() as conn:
        isb = [p for p in tool_agent_service.load_catalog(conn) if p.school == "ISB"]
    assert body["reply"].startswith(f"Formations proposées par ISB ({len(isb)}) :")
    # Noms officiels exacts (jamais traduits), et aucune formation oubliée.
    assert all(program.name in body["reply"] and f"({program.code})" in body["reply"] for program in isb)
    assert "- Bachelor in Business Administration (BBA) : Licence, 3 ans, en anglais" in body["reply"]
    assert "(MBA) (MBA)" not in body["reply"]

    general = client.post("/api/v1/chat/message", headers=guest.headers,
                          json={"message": "Quelles formations proposez-vous ?"}).json()
    assert general["reply"].startswith("Nos formations (") and calls == []
    # Sujet absent du catalogue : le Backend répond non, sans dérouler toute la liste.
    astronomy = client.post("/api/v1/chat/message", headers=guest.headers,
                            json={"message": "Est-ce que vous avez des formations en astronomie ?"}).json()
    assert astronomy["reply"].startswith("Aucune de nos formations ne correspond à « astronomie »")
    assert "ING-INFO" not in astronomy["reply"] and calls == []
    medicine = client.post("/api/v1/chat/message", headers=guest.headers,
                           json={"message": "Est-ce que l'IIT propose une formation en médecine ?"}).json()
    assert medicine["reply"].startswith("IIT ne propose aucune formation correspondant à « médecine »")
    assert "ING-GC" not in medicine["reply"] and calls == []
    arabizi = client.post("/api/v1/chat/message", headers=guest.headers,
                          json={"message": "chnowa les formations eli 3andkom fi ISB?"}).json()
    assert arabizi["reply"].startswith(f"Formations proposées par ISB ({len(isb)}) :") and calls == []

    # Un visiteur envoie au plus 5 messages par minute : un second visiteur pour la suite.
    second = other_guest.headers
    english = client.post("/api/v1/chat/message", headers=second,
                          json={"message": "What programs does the IIT offer?"}).json()
    assert english["reply"].startswith("Programs offered by IIT")
    assert "Cycle Ingénieur en Génie Informatique (ING-INFO) : Engineering cycle" in english["reply"]

    # Une question plus large que la liste reste traitée par le LLM, avec le résultat de l'outil.
    wider = client.post("/api/v1/chat/message", headers=second,
                        json={"message": "Je veux étudier l'informatique, c'est possible avec un bac lettres ?"}).json()
    assert wider["reply"] == "Réponse test." and '<tool_result name="rechercher_formations">' in calls[-1][0]["content"]


@requires_db
def test_chat_works_as_before_when_tools_are_disabled(guest: GuestContext, monkeypatch):
    calls = _capture_llm(monkeypatch, Settings(rag_enabled=False, agent_tools_enabled=False))
    body = client.post("/api/v1/chat/message", headers=guest.headers,
                       json={"message": "Quels sont les frais du génie informatique ?"}).json()
    assert body["tools_used"] == [] and body["next_action"] == "ask_question"
    assert "<tool_result" not in calls[0][0]["content"]


@requires_db
def test_a_broken_tool_never_breaks_the_chat(guest: GuestContext, monkeypatch):
    calls = _capture_llm(monkeypatch)

    def broken(*_args, **_kwargs):
        raise RuntimeError("panne simulée")

    monkeypatch.setattr(tools, "execute", broken)
    response = client.post("/api/v1/chat/message", headers=guest.headers,
                           json={"message": "Quels sont les frais du génie informatique ?"})
    assert response.status_code == 200, response.text
    assert response.json()["reply"] == "Réponse test."
    assert response.json()["tools_used"] == []
    assert "<tool_result" not in calls[0][0]["content"]


def test_tool_names_copied_by_the_model_are_removed_from_the_reply():
    reply = "Les frais sont de 7 800 TND pour 2026-2027. [frais_scolarite]"
    assert tool_agent_service.strip_tool_mentions(reply) == "Les frais sont de 7 800 TND pour 2026-2027."
    assert tool_agent_service.strip_tool_mentions("Voir `fiche_formation` ici.") == "Voir ici."
    assert tool_agent_service.strip_tool_mentions("Selon le guide [1], c'est ouvert.") == \
        "Selon le guide [1], c'est ouvert."  # les citations des documents restent


@requires_db
def test_chat_reply_never_shows_the_tool_name(guest: GuestContext, monkeypatch):
    async def copies_the_tool_name(messages):
        return "Les frais sont de 7 800 TND. [frais_scolarite]"

    monkeypatch.setattr(chat_service, "generate_reply", copies_the_tool_name)
    monkeypatch.setattr(chat_service, "get_settings", lambda: Settings(rag_enabled=False))
    body = client.post("/api/v1/chat/message", headers=guest.headers,
                       json={"message": "Quels sont les frais du génie informatique ?"}).json()
    assert body["reply"] == "Les frais sont de 7 800 TND."


def test_run_tool_step_without_database_returns_an_empty_step():
    from contextlib import nullcontext

    step = asyncio.run(tool_agent_service.run_tool_step(
        message="Quels sont les frais ?", search_query=None, history=[], conversation_id=str(uuid4()),
        settings=Settings(), connect=lambda: nullcontext(object()),
    ))
    assert step == tool_agent_service.ToolStep()
