"""Staff review queue for preregistrations, candidate withdrawal and staff document access."""

import pytest

from tests.conftest import TEST_PASSWORD
from tests.helpers import API, IIT, assert_error, make_program
from tests.test_appointments import submit_preregistration

pytestmark = pytest.mark.usefixtures("catalog_cleanup")


def _login(client, account) -> dict[str, str]:
    response = client.post(f"{API}/auth/login", json={"email": account.email, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_manager_reviews_and_decides_a_preregistration(client, candidate, make_account, db):
    program = make_program(client, IIT)
    prereg_id = submit_preregistration(client, candidate["headers"], program["id"])
    # The decider's account is RESTRICT-referenced: remove the file before the accounts.
    request_cleanup = lambda: db.execute("DELETE FROM preregistration WHERE id = %s", (prereg_id,))  # noqa: E731
    try:
        _review_flow(client, candidate, make_account, prereg_id)
    finally:
        request_cleanup()


def _review_flow(client, candidate, make_account, prereg_id):
    manager = _login(client, make_account("iit_manager", "IIT"))
    isb = _login(client, make_account("isb_manager", "ISB"))

    queue = client.get(f"{API}/preregistration-reviews?status=open&q=John", headers=manager)
    assert queue.status_code == 200, queue.text
    assert prereg_id in [item["id"] for item in queue.json()["items"]]
    isb_queue = client.get(f"{API}/preregistration-reviews?status=open", headers=isb)
    assert prereg_id not in [item["id"] for item in isb_queue.json()["items"]]
    assert_error(client.get(f"{API}/preregistration-reviews/{prereg_id}", headers=isb), 403, "FORBIDDEN")
    assert_error(client.get(f"{API}/preregistration-reviews", headers=candidate["headers"]), 403, "FORBIDDEN")

    detail = client.get(f"{API}/preregistration-reviews/{prereg_id}", headers=manager)
    assert detail.status_code == 200, detail.text
    assert detail.json()["institution_code"] == "IIT"
    assert [entry["to_status"] for entry in detail.json()["history"]] == ["submitted"]

    # A request for documents needs an explanation for the candidate.
    missing = client.patch(f"{API}/preregistration-reviews/{prereg_id}/decision", headers=manager,
                           json={"status": "complement_required"})
    assert_error(missing, 422, "VALIDATION_ERROR")
    complement = client.patch(f"{API}/preregistration-reviews/{prereg_id}/decision", headers=manager,
                              json={"status": "complement_required", "comment": "Ajoutez le relevé de L2."})
    assert complement.status_code == 200, complement.text
    validated = client.patch(f"{API}/preregistration-reviews/{prereg_id}/decision", headers=manager,
                             json={"status": "validated"})
    assert validated.status_code == 200, validated.text
    assert [e["to_status"] for e in validated.json()["history"]] == [
        "submitted", "complement_required", "validated"]

    mine = client.get(f"{API}/preregistrations/me", headers=candidate["headers"]).json()["items"][0]
    assert mine["status"] == "validated"

    # Undo window: the author can take back a decision just made.
    assert validated.json()["undo_until"] is not None
    undone = client.post(f"{API}/preregistration-reviews/{prereg_id}/decision/undo", headers=manager)
    assert undone.status_code == 200, undone.text
    assert undone.json()["status"] == "complement_required"
    assert undone.json()["undo_until"] is None
    assert_error(client.post(f"{API}/preregistration-reviews/{prereg_id}/decision/undo", headers=manager),
                 409, "CONFLICT")
    client.patch(f"{API}/preregistration-reviews/{prereg_id}/decision", headers=manager, json={"status": "validated"})

    # No transcript and no interview: accepting needs an explicit acknowledgement.
    blind = client.patch(f"{API}/preregistration-reviews/{prereg_id}/decision", headers=manager,
                         json={"status": "accepted", "comment": "Bienvenue."})
    assert_error(blind, 409, "EVIDENCE_MISSING")
    assert {d["issue"] for d in blind.json()["error"]["details"]} == {"no_transcript", "no_interview"}
    accepted = client.patch(f"{API}/preregistration-reviews/{prereg_id}/decision", headers=manager,
                            json={"status": "accepted", "comment": "Bienvenue.", "acknowledge_missing": True})
    assert accepted.status_code == 200, accepted.text
    again = client.patch(f"{API}/preregistration-reviews/{prereg_id}/decision", headers=manager,
                         json={"status": "rejected", "comment": "Erreur"})
    assert_error(again, 409, "CONFLICT")
    # Once decided, the candidate can no longer withdraw.
    assert_error(client.post(f"{API}/preregistrations/{prereg_id}/withdraw", headers=candidate["headers"]),
                 409, "CONFLICT")
    mine = client.get(f"{API}/preregistrations/me", headers=candidate["headers"]).json()["items"][0]
    assert mine["status"] == "accepted"
    assert mine["decision_comment"] == "Bienvenue."


def test_candidate_withdraws_and_can_apply_again(client, candidate, make_account):
    program = make_program(client, IIT)
    prereg_id = submit_preregistration(client, candidate["headers"], program["id"])
    other = _login(client, make_account("candidate"))
    assert_error(client.post(f"{API}/preregistrations/{prereg_id}/withdraw", headers=other), 404, "NOT_FOUND")

    withdrawn = client.post(f"{API}/preregistrations/{prereg_id}/withdraw", headers=candidate["headers"])
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "withdrawn"
    # The live-request uniqueness no longer blocks a new request for the same programme.
    submit_preregistration(client, candidate["headers"], program["id"])


def test_candidate_deletes_one_of_their_documents(client, candidate, make_account, db):
    import uuid

    document_id = db.execute(
        """INSERT INTO candidate_document
               (candidate_id, doc_type, original_filename, storage_path, mime_type, size_bytes)
           VALUES (%s, 'transcript', 'releve.pdf', %s, 'application/pdf', 10)
           RETURNING id""",
        (candidate["id"], f"delete-test/{uuid.uuid4()}.pdf"),
    ).fetchone()[0]
    url = f"{API}/candidates/me/documents/{document_id}"
    stranger = _login(client, make_account("candidate"))
    assert_error(client.delete(url, headers=stranger), 403, "FORBIDDEN")
    assert client.delete(url, headers=candidate["headers"]).status_code == 204
    assert_error(client.get(url, headers=candidate["headers"]), 404, "NOT_FOUND")
