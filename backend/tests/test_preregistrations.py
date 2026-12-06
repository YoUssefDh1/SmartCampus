import pytest

from app.main import app
from tests.conftest import TEST_PASSWORD
from tests.helpers import API, CURRENT_YEAR, assert_error, make_program, make_specialty

pytestmark = pytest.mark.usefixtures("catalog_cleanup")


def test_preregistration_draft_and_submission_routes_are_exposed():
    paths = app.openapi()["paths"]
    assert f"{API}/preregistrations" in paths
    assert f"{API}/preregistrations/me/drafts" in paths
    assert f"{API}/preregistrations/drafts/{{draft_id}}/submit" in paths
    assert f"{API}/preregistrations/me" in paths


def test_candidate_can_save_partial_draft_then_submit_after_validation(client, candidate):
    program = make_program(client, cycle="engineering")
    specialty = make_specialty(client, program["id"])

    created = client.post(f"{API}/preregistrations", headers=candidate["headers"], json={})
    assert created.status_code == 201, created.text
    draft = created.json()
    draft_id = draft["id"]
    assert draft["status"] == "draft"
    assert draft["candidate_name"] == "John Doe"
    assert draft["candidate_email"] == candidate["email"]
    assert draft["program_id"] is None

    updated = client.patch(
        f"{API}/preregistrations/drafts/{draft_id}",
        headers=candidate["headers"],
        json={
            "program_id": program["id"],
            "specialty_id": specialty["id"],
            "academic_year": CURRENT_YEAR,
            "phone": " +216 20 000 000 ",
            "school_level": "Cycle préparatoire",
            "declared_average": 14.5,
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["phone"] == "+216 20 000 000"
    assert updated.json()["program_name"] == program["name"]
    assert updated.json()["specialty_name"] == specialty["name"]

    drafts = client.get(f"{API}/preregistrations/me/drafts", headers=candidate["headers"])
    assert drafts.status_code == 200, drafts.text
    assert drafts.json()["total"] == 1
    assert drafts.json()["items"][0]["id"] == draft_id

    invalid_specialty = client.patch(
        f"{API}/preregistrations/drafts/{draft_id}",
        headers=candidate["headers"],
        json={"program_id": "00000000-0000-0000-0000-000000000001"},
    )
    assert_error(invalid_specialty, 404, "NOT_FOUND")

    submitted = client.post(
        f"{API}/preregistrations/drafts/{draft_id}/submit",
        headers=candidate["headers"],
        json={"data_processing_consent": True},
    )
    assert submitted.status_code == 201, submitted.text
    preregistration = submitted.json()
    assert preregistration["status"] == "submitted"
    assert preregistration["program_id"] == program["id"]
    assert preregistration["consent_id"]
    assert float(preregistration["declared_average"]) == 14.5

    submitted_draft = client.get(
        f"{API}/preregistrations/drafts/{draft_id}",
        headers=candidate["headers"],
    )
    assert submitted_draft.status_code == 200
    assert submitted_draft.json()["status"] == "submitted"
    assert submitted_draft.json()["preregistration_id"] == preregistration["id"]

    mine = client.get(f"{API}/preregistrations/me", headers=candidate["headers"])
    assert mine.status_code == 200, mine.text
    assert mine.json()["total"] == 1
    assert mine.json()["items"][0]["id"] == preregistration["id"]

    duplicate = client.post(
        f"{API}/preregistrations",
        headers=candidate["headers"],
        json={
            "program_id": program["id"],
            "specialty_id": specialty["id"],
            "academic_year": CURRENT_YEAR,
            "phone": "+216 20 000 000",
            "school_level": "Cycle préparatoire",
        },
    ).json()
    assert_error(
        client.post(
            f"{API}/preregistrations/drafts/{duplicate['id']}/submit",
            headers=candidate["headers"],
            json={"data_processing_consent": True},
        ),
        409,
        "CONFLICT",
    )

    assert_error(
        client.patch(
            f"{API}/preregistrations/drafts/{draft_id}",
            headers=candidate["headers"],
            json={"phone": "+216 21 111 111"},
        ),
        409,
        "CONFLICT",
    )
    assert_error(
        client.post(
            f"{API}/preregistrations/drafts/{draft_id}/submit",
            headers=candidate["headers"],
            json={"data_processing_consent": True},
        ),
        409,
        "CONFLICT",
    )


def test_submission_reports_missing_fields_and_requires_explicit_consent(client, candidate):
    draft = client.post(f"{API}/preregistrations", headers=candidate["headers"], json={}).json()

    missing = client.post(
        f"{API}/preregistrations/drafts/{draft['id']}/submit",
        headers=candidate["headers"],
        json={"data_processing_consent": True},
    )
    error = assert_error(missing, 422, "VALIDATION_ERROR")
    assert {item["field"] for item in error["details"]} == {
        "program_id", "academic_year", "phone", "school_level",
    }

    no_consent = client.post(
        f"{API}/preregistrations/drafts/{draft['id']}/submit",
        headers=candidate["headers"],
        json={"data_processing_consent": False},
    )
    assert no_consent.status_code == 422
    assert any(
        detail["field"] == "data_processing_consent"
        for detail in no_consent.json()["error"]["details"]
    )


def test_preregistration_drafts_are_private_and_candidate_only(client, candidate, make_account):
    draft = client.post(f"{API}/preregistrations", headers=candidate["headers"], json={}).json()
    stranger = make_account("candidate")
    stranger_login = client.post(f"{API}/auth/login", json={
        "email": stranger.email,
        "password": TEST_PASSWORD,
    })
    stranger_headers = {"Authorization": f"Bearer {stranger_login.json()['access_token']}"}

    assert_error(
        client.get(f"{API}/preregistrations/drafts/{draft['id']}", headers=stranger_headers),
        404,
        "NOT_FOUND",
    )

    admin = make_account("admin")
    admin_login = client.post(f"{API}/auth/login", json={
        "email": admin.email,
        "password": TEST_PASSWORD,
    })
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    assert_error(
        client.get(f"{API}/preregistrations/me/drafts", headers=admin_headers),
        403,
        "FORBIDDEN",
    )
