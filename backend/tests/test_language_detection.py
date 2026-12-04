import pytest

from app.agents.language import CONFIDENT_THRESHOLD, detect_language


@pytest.mark.parametrize(
    ("text", "expected_language"),
    [
        ("Je veux être ingénieur.", "fr"),
        ("شنوة شروط القبول في IIT؟", "tn-arabic"),
        ("nheb nwali ingenieur chnoua tansahni", "arabizi"),
        ("Nheb formation en informatique ama ma3andich info", "mixed"),
        ("asdf qwerty", "unknown"),
        ("9adech yetkallef el master?", "arabizi"),
        ("kifeh na9ra fel IIT", "arabizi"),
        ("chnia el chourout ta3 big data", "arabizi"),
        ("Bonjour, quels sont les frais du master M2 en industries 4.0 ?", "fr"),
        ("Quelles sont les conditions pour la L3 ?", "fr"),
        ("Quel diplôme faut-il pour candidater au Master en comptabilité de l'ISB ?", "fr"),
        ("Combien coûte le MBA de l'ISB ?", "fr"),
        ("Jusqu'à quand peut-on s'inscrire en licence nationale de droit privé ?", "fr"),
        ("w 9adech el frais mte3ou?", "mixed"),
        ("What are the fees for the MBA?", "en"),
        ("What languages do I need for the ISB MBA?", "en"),
        ("Hello, which programs does IIT offer?", "en"),
        ("Quels sont les frais pour le MBA ?", "fr"),
    ],
)
def test_detect_language_for_supported_inputs(text, expected_language):
    detection = detect_language(text)

    assert detection.language == expected_language
    assert (detection.confidence >= CONFIDENT_THRESHOLD) == (expected_language != "unknown")
