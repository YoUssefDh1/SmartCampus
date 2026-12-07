from uuid import uuid4

import pytest
from psycopg.types.json import Jsonb

from app.core.errors import ForbiddenError
from app.core.security import Actor, Role
from app.main import app
from app.services.equivalence_comparison_service import _pair_score, _hours, compare_candidate_curriculum
from tests.conftest import TEST_PASSWORD, requires_db


def test_equivalence_comparison_and_review_routes_are_exposed():
    path = "/api/v1/candidates/me/equivalence-comparisons"
    paths = app.openapi()["paths"]
    assert paths[path]["post"]["summary"]
    assert paths[path]["get"]["summary"]
    assert f"{path}/{{report_id}}" in paths
    assert "/api/v1/equivalence-reports" in paths
    assert "/api/v1/equivalence-reports/{report_id}/decision" in paths


def test_pair_score_uses_only_dimensions_available_in_both_sources():
    candidate = {
        "name": "Algorithmique",
        "content": "Structures de données et algorithmes",
        "competencies": "Analyser la complexité",
        "credits": 5.0,
        "hours": 30.0,
    }
    official = {
        "name": "Algorithmique",
        "description": "Contenu: Structures de données et algorithmes. Compétences: Analyser la complexité.",
        "credits": 5.0,
        "hours": 30.0,
    }

    score, dimensions = _pair_score(candidate, official)

    assert score == pytest.approx(1.0)
    assert dimensions["name"] == pytest.approx(1.0)
    assert dimensions["content"] == pytest.approx(1.0)
    assert dimensions["competencies"] == pytest.approx(1.0)
    assert dimensions["credits"] == pytest.approx(1.0)
    assert dimensions["hours"] == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("description", "expected"),
    [("Volume horaire : 30 heures", 30.0), ("Travaux pratiques (12,5 h)", 12.5), ("Cours magistral", None)],
)
def test_official_hours_are_parsed_only_when_present(description, expected):
    assert _hours(description) == expected


def test_comparison_requires_candidate_role():
    with pytest.raises(ForbiddenError):
        compare_candidate_curriculum(None, Actor(uuid4(), Role.ADMIN), uuid4(), uuid4())


@requires_db
def test_candidate_comparison_persists_report_and_manager_decides(
    client, candidate, make_account, db
):
    marker = uuid4().hex[:8]
    program_id = db.execute(
        """
        INSERT INTO program (institution_id, code, name, cycle)
        SELECT id, %s, 'Programme SA71 de test', 'engineering'
          FROM institution WHERE code = 'IIT'
        RETURNING id
        """,
        (f"T-SA71-{marker}",),
    ).fetchone()[0]
    curriculum_id = db.execute(
        """
        INSERT INTO curriculum (program_id, academic_year, version, is_active)
        VALUES (%s, '2026-2027', 1, true) RETURNING id
        """,
        (program_id,),
    ).fetchone()[0]
    subject_id = db.execute(
        """
        INSERT INTO subject (code, name, description)
        VALUES (%s, 'Algorithmique', %s) RETURNING id
        """,
        (f"T-SA71-{marker}", "Contenu: Structures de données et algorithmes. "
         "Compétences: Analyser la complexité. Volume horaire: 30 heures."),
    ).fetchone()[0]
    missing_subject_id = db.execute(
        "INSERT INTO subject (code, name, description) VALUES (%s, 'Electronique', NULL) RETURNING id",
        (f"T-SA71-M-{marker}",),
    ).fetchone()[0]
    db.execute(
        """
        INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits)
        VALUES (%s, %s, 1, 1, 5), (%s, %s, 1, 2, 5)
        """,
        (curriculum_id, subject_id, curriculum_id, missing_subject_id),
    )
    db.execute(
        """
        INSERT INTO candidate_document
            (candidate_id, doc_type, original_filename, storage_path, mime_type, size_bytes, extracted_data)
        VALUES (%s, 'transcript', 'releve.pdf', %s, 'application/pdf', 100, %s),
               (%s, 'subject_description', 'descriptif.pdf', %s, 'application/pdf', 100, %s)
        """,
        (
            candidate["id"], f"candidates/{candidate['id']}/{marker}-transcript.pdf",
            Jsonb({"subjects": [{"name": "Algorithmique", "credits": 5}]}),
            candidate["id"], f"candidates/{candidate['id']}/{marker}-description.pdf",
            Jsonb({
                "course_name": "Algorithmique",
                "content": "Structures de données et algorithmes",
                "objectives": "Analyser la complexité",
                "hours": 30,
            }),
        ),
    )

    report_id = None
    try:
        response = client.post(
            "/api/v1/candidates/me/equivalence-comparisons",
            headers=candidate["headers"],
            json={"program_id": str(program_id), "curriculum_id": str(curriculum_id)},
        )
        assert response.status_code == 201, response.text
        result = response.json()
        report_id = result["id"]
        assert result["status"] == "to_review"
        assert result["indicator_percent"] == 50.0
        assert result["matched_subjects_count"] == 1
        assert result["matched_subjects"][0]["score_percent"] == 100.0
        assert result["matched_subjects"][0]["dimensions"]["hours"] == 100.0
        assert result["missing_subjects"] == [{
            "name": "Electronique", "code": f"T-SA71-M-{marker}",
            "credits": 5.0, "hours": None, "is_mandatory": True,
        }]

        candidate_reports = client.get(
            "/api/v1/candidates/me/equivalence-comparisons",
            headers=candidate["headers"],
        )
        assert candidate_reports.status_code == 200, candidate_reports.text
        assert candidate_reports.json()["total"] == 1
        assert candidate_reports.json()["items"][0]["id"] == report_id

        iit_manager = make_account("iit_manager", "IIT")
        manager_login = client.post("/api/v1/auth/login", json={
            "email": iit_manager.email,
            "password": TEST_PASSWORD,
        })
        assert manager_login.status_code == 200, manager_login.text
        manager_headers = {"Authorization": f"Bearer {manager_login.json()['access_token']}"}

        review_queue = client.get(
            "/api/v1/equivalence-reports?status=to_review",
            headers=manager_headers,
        )
        assert review_queue.status_code == 200, review_queue.text
        assert review_queue.json()["items"][0]["id"] == report_id

        isb_manager = make_account("isb_manager", "ISB")
        isb_login = client.post("/api/v1/auth/login", json={
            "email": isb_manager.email,
            "password": TEST_PASSWORD,
        })
        isb_headers = {"Authorization": f"Bearer {isb_login.json()['access_token']}"}
        denied = client.patch(
            f"/api/v1/equivalence-reports/{report_id}/decision",
            headers=isb_headers,
            json={"status": "validated", "decision_comment": "Hors périmètre"},
        )
        assert denied.status_code == 403

        decision = client.patch(
            f"/api/v1/equivalence-reports/{report_id}/decision",
            headers=manager_headers,
            json={"status": "validated", "decision_comment": "Pièces vérifiées."},
        )
        assert decision.status_code == 200, decision.text
        assert decision.json()["status"] == "validated"
        assert decision.json()["decision_comment"] == "Pièces vérifiées."
        assert decision.json()["decided_by_name"] == f"{iit_manager.first_name} {iit_manager.last_name}"

        candidate_detail = client.get(
            f"/api/v1/candidates/me/equivalence-comparisons/{report_id}",
            headers=candidate["headers"],
        )
        assert candidate_detail.status_code == 200
        assert candidate_detail.json()["status"] == "validated"

        duplicate_decision = client.patch(
            f"/api/v1/equivalence-reports/{report_id}/decision",
            headers=manager_headers,
            json={"status": "refused"},
        )
        assert duplicate_decision.status_code == 409

        # A decision taken by mistake can be reopened, then decided again.
        assert client.post(
            f"/api/v1/equivalence-reports/{report_id}/reopen", headers=isb_headers,
        ).status_code == 403
        reopened = client.post(f"/api/v1/equivalence-reports/{report_id}/reopen", headers=manager_headers)
        assert reopened.status_code == 200, reopened.text
        assert reopened.json()["status"] == "to_review"
        assert reopened.json()["decision_comment"] is None
        assert client.post(
            f"/api/v1/equivalence-reports/{report_id}/reopen", headers=manager_headers,
        ).status_code == 409
        corrected = client.patch(
            f"/api/v1/equivalence-reports/{report_id}/decision",
            headers=manager_headers,
            json={"status": "validated", "decision_comment": "Pièces vérifiées."},
        )
        assert corrected.status_code == 200, corrected.text

        stranger = make_account("candidate", email=f"stranger-{marker}@example.com")
        stranger_login = client.post("/api/v1/auth/login", json={
            "email": stranger.email,
            "password": TEST_PASSWORD,
        })
        stranger_headers = {"Authorization": f"Bearer {stranger_login.json()['access_token']}"}
        assert client.get(
            f"/api/v1/candidates/me/equivalence-comparisons/{report_id}",
            headers=stranger_headers,
        ).status_code == 404
    finally:
        if report_id:
            db.execute("DELETE FROM equivalence_report WHERE id = %s", (report_id,))
        db.execute("DELETE FROM candidate_document WHERE candidate_id = %s", (candidate["id"],))
        db.execute("DELETE FROM program WHERE id = %s", (program_id,))
        db.execute("DELETE FROM subject WHERE id IN (%s, %s)", (subject_id, missing_subject_id))
